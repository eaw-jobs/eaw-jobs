#!/usr/bin/env python3
"""Parse Placement Partner vacancy pages into the job schema render.py uses.

Fetching lives in scan.py; this module only reads HTML, so it can be tested
against saved pages.

  python3 pp_parse.py list   board.html          -> vacancy references found
  python3 pp_parse.py parse  JHB000371.html ...  -> jobs.json on stdout
  python3 pp_parse.py report JHB000371.html      -> which fields resolved, which did not
"""
import json, re, sys, pathlib
from bs4 import BeautifulSoup

CLIENT = "energy_at_work"
BOARD = f"https://webapp.placementpartner.com/wi/weblinks.php?id={CLIENT}"
VACANCY = f"https://webapp.placementpartner.com/wi/vacancy?id={CLIENT}&vacancy_ref={{ref}}"

# PP renders each field as a label/value pair. Matching on the label text
# survives template changes far better than positional selectors do.
FIELD_MAP = {
    "job title":   "title",
    "position":    "title",
    "reference":   "ref",
    "ref":         "ref",
    "job sector":  "sector",
    "sector":      "sector",
    "category":    "sector",
    "region":      "location",
    "location":    "location",
    "area":        "location",
    "vacancy type": "jobtype",
    "type":        "jobtype",
    "salary":      "salary",
    "remuneration": "salary",
    "package":     "salary",
    "closing date": "closing_date",
    "start date":  "start_date",
    "consultant":  "consultant",
}

REQ_HEADINGS = re.compile(
    r"(minimum\s+)?(requirements|qualifications|criteria|what you.ll need|skills|experience required)",
    re.I)


def _txt(node):
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def list_refs(html):
    """Vacancy references on the board, in board order."""
    soup = BeautifulSoup(html, "lxml")
    refs = []
    for a in soup.select('a[href*="vacancy_ref="]'):
        m = re.search(r"vacancy_ref=([A-Za-z0-9_-]+)", a.get("href", ""))
        if m:
            r = m.group(1).split("-")[0]          # apply links carry a -CONSULTANT suffix
            if r not in refs:
                refs.append(r)
    return refs


def _fields(soup):
    out = {}
    for field in soup.select(".job-spec-field"):
        label = _txt(field.select_one(".job-spec-label")).rstrip(":").lower()
        value = _txt(field.select_one(".job-spec-value, .job_spec_value"))
        if not value:
            clone = BeautifulSoup(str(field), "lxml")
            for lab in clone.select(".job-spec-label"):
                lab.decompose()
            value = _txt(clone)
        key = FIELD_MAP.get(label)
        if key and value and key not in out:
            out[key] = value
    return out


def _requirements(soup):
    """Bullet lines under a requirements-ish heading, else any bulleted list."""
    for ul in soup.find_all(["ul", "ol"]):
        prev = ul.find_previous(string=REQ_HEADINGS)
        if prev:
            items = [_txt(li) for li in ul.find_all("li")]
            if items:
                return [i for i in items if len(i) > 8]
    items = []
    for ul in soup.find_all(["ul", "ol"]):
        items += [_txt(li) for li in ul.find_all("li")]
    items = [i for i in items if len(i) > 8]
    if items:
        return items
    # some adverts use plain lines with bullet glyphs rather than list markup
    body = _txt(soup.select_one(".job-spec") or soup)
    return [l.strip(" •-–●✅\t") for l in re.split(r"[•●✅]|\n", body) if 12 < len(l.strip()) < 160][:8]


def parse(html, ref=None):
    soup = BeautifulSoup(html, "lxml")
    job = {"title": "", "ref": ref or "", "sector": "", "location": "",
           "jobtype": "", "salary": "", "flag": "", "closing": "", "requirements": []}
    job.update(_fields(soup))

    if not job["title"]:
        job["title"] = _txt(soup.select_one("#job_spec_title, h1, .job-spec-value"))
    if not job["ref"]:
        m = re.search(r"vacancy_ref=([A-Za-z0-9_-]+)", html)
        job["ref"] = m.group(1).split("-")[0] if m else ""

    # PP prints the advertised window as "31 Aug 2026 - 30 Sep 2026"
    dates = [_txt(d) for d in soup.select(".pp-date")]
    if dates:
        job["posted"] = dates[0]
    if len(dates) >= 2:
        job["closing"] = f"Applications close {dates[1]}"
    elif job.get("closing_date"):
        job["closing"] = f"Applications close {job['closing_date']}"

    ribbon = _txt(soup.select_one(".ribbon"))
    if ribbon and ribbon.lower() not in (job["jobtype"] or "").lower():
        job["jobtype"] = job["jobtype"] or ribbon
    if re.search(r"pipeline", html, re.I):
        job["flag"] = "Pipeline"

    job["requirements"] = _requirements(soup)[:6]
    # full advert text: context for the optional copywriter, never printed as-is
    spec = soup.select_one(".job-spec, #job_spec, .job-description") or soup.body or soup
    job["advert"] = _txt(spec)[:4000]
    job["apply_url"] = VACANCY.format(ref=job["ref"])
    job.pop("closing_date", None)
    job.pop("start_date", None)
    return job


REQUIRED = ["title", "ref", "sector", "location", "jobtype", "salary", "requirements"]


def report(job):
    missing = [f for f in REQUIRED if not job.get(f)]
    for f in REQUIRED:
        v = job.get(f)
        shown = (v if isinstance(v, str) else f"{len(v)} items") or "—"
        print(f"  {'ok ' if v else 'MISS'}  {f:14} {str(shown)[:72]}")
    return missing


if __name__ == "__main__":
    mode, paths = sys.argv[1], sys.argv[2:]
    if mode == "list":
        for r in list_refs(pathlib.Path(paths[0]).read_text()):
            print(r)
    elif mode == "parse":
        jobs = []
        for p in paths:
            ref = re.sub(r"\.html?$", "", pathlib.Path(p).name)
            jobs.append(parse(pathlib.Path(p).read_text(), ref))
        print(json.dumps(jobs, indent=1))
    elif mode == "report":
        for p in paths:
            print(f"\n{p}")
            miss = report(parse(pathlib.Path(p).read_text()))
            print("  ->", "all required fields resolved" if not miss else f"MISSING: {', '.join(miss)}")
    else:
        sys.exit(__doc__)
