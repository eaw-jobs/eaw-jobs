#!/usr/bin/env python3
"""Find vacancies added to the EAW jobs board in the last week.

The jobs board on eaw.co.za is Placement Partner's board embedded in the page, so
the scan reads Placement Partner's board for energy_at_work directly:

  1. read the board and list every vacancy reference on it
  2. open only the vacancies this system has never seen before
  3. keep those advertised within the last LOOKBACK_DAYS days
     (or with no advertised date, so nothing new slips through)
  4. write each one to jobs/inbox/REF.json for prepare.py

data/seen.json remembers every reference ever seen, so each run only opens new
vacancies. The very first run marks everything as seen and only takes what was
advertised in the last week, so old vacancies are not posted in a burst.

Fetching is polite: one run a week, one request every few seconds, identified
by its User-Agent.

  python3 scan.py                       # live
  python3 scan.py --board board.html    # from saved HTML (testing)
"""
import argparse, json, os, re, time, datetime as dt

import requests

import config, store, source, pp_parse

LOOKBACK_DAYS = int(config.env("LOOKBACK_DAYS", "7"))
DELAY = float(config.env("SCAN_DELAY", "3"))
SEEN = config.DATA / "seen.json"
UA = "EAW-jobs-bot/1.0 (Energy at Work Projects; weekly vacancy check; www.eaw.co.za)"


class Fetcher:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA
        self.first = True

    def get(self, url):
        if not self.first:
            time.sleep(DELAY)
        self.first = False
        r = self.s.get(url, timeout=45)
        r.raise_for_status()
        return r.text


def parse_date(s):
    return store.closing_date({"closing_date": s or ""})


def scan(fetch, today=None):
    """fetch(url) -> html. Returns a report dict; writes inbox files and seen.json."""
    today = today or store.today()
    seen = store.load(SEEN, {})
    first_run = not seen
    ledger = store.load(config.LEDGER, {})
    queued = {q["ref"] for q in store.load(config.QUEUE, [])}
    complete, incomplete = source.load()
    inbox = {j["ref"] for j in complete}
    retry = {j["ref"] for j in incomplete if j.get("source") == "jobs board scan"}

    refs = pp_parse.list_refs(fetch(pp_parse.BOARD))
    report = {"on_board": refs, "new": [], "old": [], "incomplete": [], "errors": [], "first_run": first_run}
    if not refs:
        report["errors"].append("The jobs board returned no vacancies. Placement Partner's page "
                                "may have changed or been unavailable; nothing was added.")
        return report

    cutoff = today - dt.timedelta(days=LOOKBACK_DAYS)
    for ref in refs:
        if (ref in seen or ref in ledger or ref in queued or ref in inbox) and ref not in retry:
            seen.setdefault(ref, {"first_seen": today.isoformat()})
            continue
        try:
            job = pp_parse.parse(fetch(pp_parse.VACANCY.format(ref=ref)), ref)
        except Exception as e:                       # one bad page must not stop the scan
            report["errors"].append(f"{ref}: could not read the vacancy page ({type(e).__name__})")
            continue
        posted = parse_date(job.get("posted"))
        seen[ref] = {"first_seen": today.isoformat(), "posted": posted.isoformat() if posted else "",
                     "title": job.get("title", "")}
        if posted and posted < cutoff:
            report["old"].append(f"{ref} ({job.get('title', '')}, advertised {posted})")
            continue
        job = source.normalise(job)
        job["source"] = "jobs board scan"
        job["found"] = today.isoformat()
        missing = source.problems(job)
        config.INBOX.mkdir(parents=True, exist_ok=True)
        (config.INBOX / f"{ref}.json").write_text(json.dumps(job, indent=1, ensure_ascii=False) + "\n")
        if missing:
            report["incomplete"].append(f"{ref} ({job.get('title') or 'no title'}): could not read "
                                        f"{', '.join(missing)}. Fix jobs/inbox/{ref}.json or it is skipped")
        else:
            report["new"].append(f"{ref} {job['title']}")

    # forget references that left the board more than 90 days ago, so seen.json stays small
    keep = set(refs)
    for ref, rec in list(seen.items()):
        if ref not in keep and rec.get("first_seen", "") < (today - dt.timedelta(days=90)).isoformat():
            del seen[ref]
    store.save(SEEN, seen)
    return report


def summary(r):
    lines = [f"### Jobs board scan: {len(r['on_board'])} vacancies on the board",
             f"- New this week: {len(r['new'])}" + (" (first run: older vacancies marked as seen)" if r["first_run"] else "")]
    lines += [f"  - {n}" for n in r["new"]]
    if r["incomplete"]:
        lines += ["- Need a fix before they can be posted:"] + [f"  - {n}" for n in r["incomplete"]]
    if r["old"]:
        lines += [f"- Not new (advertised before the last {LOOKBACK_DAYS} days): {len(r['old'])}"]
    if r["errors"]:
        lines += ["- Problems:"] + [f"  - {e}" for e in r["errors"]]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", help="saved board HTML instead of fetching (vacancy pages from --pages)")
    ap.add_argument("--pages", help="folder of saved vacancy pages named REF.html")
    a = ap.parse_args()
    if a.board:
        pages = a.pages or "."
        def fetch(url):
            if url == pp_parse.BOARD:
                return open(a.board).read()
            ref = re.search(r"vacancy_ref=([A-Za-z0-9_-]+)", url).group(1)
            return open(os.path.join(pages, f"{ref}.html")).read()
    else:
        fetch = Fetcher().get
    try:
        r = scan(fetch)
    except requests.RequestException as e:
        r = {"on_board": [], "new": [], "old": [], "incomplete": [], "first_run": False,
             "errors": [f"Could not reach the jobs board ({type(e).__name__}). "
                        "This week's review only includes vacancies already waiting."]}
    md = summary(r)
    print(md)
    (config.DATA / "last_scan.md").write_text(md + "\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write(md + "\n\n")


if __name__ == "__main__":
    main()
