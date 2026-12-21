#!/usr/bin/env python3
"""Wednesday run, part 1: pick new vacancies, build brochures + captions, write the review page.

Nothing is posted here. The workflow then waits for an EAW approver; approve.py
runs only after someone approves in GitHub.

  python3 prepare.py [--skip REF,REF]
"""
import argparse, html, json, os, re, shutil

from PIL import Image

import config, store, source, copywriter, caption, render

PLATFORMS = ("facebook", "instagram", "linkedin")
IG_SIZE = 1440        # Instagram's largest feed width; also what the review page shows


def week_id():
    y, w, _ = store.today().isocalendar()
    return f"{y}-W{w:02d}"


def select(jobs, ledger, queue, skip):
    queued = {q["ref"] for q in queue}
    picked, skipped = [], []
    for job in jobs:
        ref = job["ref"]
        left = store.days_left(job)
        if ref in skip:
            skipped.append((ref, "skipped on request"))
        elif ref in ledger and ledger[ref].get("status") != "rejected":
            skipped.append((ref, f"already {ledger[ref].get('status', 'handled')}"))
        elif ref in queued:
            skipped.append((ref, "already approved and waiting to post"))
        elif left is not None and left < config.MIN_DAYS_LEFT:
            skipped.append((ref, f"closes in {left} day(s), too soon to post"))
        elif ref in {p["ref"] for p in picked}:
            skipped.append((ref, "duplicate in inbox"))
        else:
            picked.append(job)
    for job in picked[config.MAX_PER_WEEK:]:
        skipped.append((job["ref"], f"held for next week (weekly cap {config.MAX_PER_WEEK})"))
    return picked[:config.MAX_PER_WEEK], skipped


def tidy_inbox(ledger):
    """Move inbox files whose vacancy is fully posted or has closed into jobs/done/."""
    jobs, _ = source.load()
    for job in jobs:
        status = ledger.get(job["ref"], {}).get("status")
        left = store.days_left(job)
        if status in ("posted", "expired", "failed") or (left is not None and left < 0):
            src = config.ROOT / job["_file"]
            if src.exists():
                config.DONE.mkdir(parents=True, exist_ok=True)
                shutil.move(src, config.DONE / src.name)


def build_post(job, tmp):
    ref = job["ref"]
    render.render([job], ["paper"], tmp)
    png_src = tmp / f"{ref}_paper.png"
    folder = config.POSTS / ref
    folder.mkdir(parents=True, exist_ok=True)
    png = folder / "brochure.png"
    shutil.move(png_src, png)

    config.IMAGES.mkdir(parents=True, exist_ok=True)
    jpg = config.IMAGES / f"{ref}.jpg"
    Image.open(png).convert("RGB").resize((IG_SIZE, IG_SIZE), Image.LANCZOS).save(
        jpg, "JPEG", quality=92, optimize=True, progressive=True)

    caps = {}
    for p in PLATFORMS:
        text = caption.build(job, p)
        (folder / f"{p}.txt").write_text(text)
        caps[p] = len(text)
    (folder / "job.json").write_text(json.dumps(
        {k: v for k, v in job.items() if not k.startswith("_")}, indent=1, ensure_ascii=False))

    return {"ref": ref, "title": job["title"], "sector": job["sector"],
            "closing_date": (store.closing_date(job) or "") and store.closing_date(job).isoformat(),
            "image_png": str(png.relative_to(config.ROOT)),
            "image_jpg": str(jpg.relative_to(config.ROOT)),
            "image_url": f"{config.pages_url()}/b/{ref}.jpg" if config.pages_url() else "",
            "caption_chars": caps}


def run_url():
    s, r, i = (os.environ.get(k, "") for k in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID"))
    return f"{s}/{r}/actions/runs/{i}" if s and r and i else ""


def scan_report():
    """The jobs-board scan writes data/last_scan.md just before prepare runs."""
    f = config.DATA / "last_scan.md"
    if not f.exists() or store.dt.date.fromtimestamp(f.stat().st_mtime) != store.today():
        return ""
    items = []
    for line in f.read_text().splitlines():
        if line.startswith("### "):
            continue
        indent = line.startswith("  - ")
        text = html.escape(line.strip().lstrip("- ").strip())
        if text:
            items.append(f'<li class="{"sub" if indent else ""}">{text}</li>')
    return f'<section class="skip"><h3>Jobs board scan</h3><ul>{"".join(items)}</ul></section>'


def review_page(week, posts, skipped):
    """Static page on GitHub Pages so approvers can read every post on their phone."""
    e = html.escape
    cards = []
    for p in posts:
        tabs = "".join(
            f'<details{" open" if n == "facebook" else ""}><summary>{n.title()} '
            f'<span>{p["caption_chars"][n]} chars</span></summary>'
            f'<pre>{e((config.POSTS / p["ref"] / f"{n}.txt").read_text())}</pre></details>'
            for n in PLATFORMS)
        closes = f'Closes {e(p["closing_date"])}' if p["closing_date"] else "No closing date"
        cards.append(f'''<article><img src="../../b/{e(p["ref"])}.jpg" alt="{e(p["title"])} brochure" loading="lazy">
<div class="body"><h2>{e(p["title"])}</h2><p class="meta">{e(p["ref"])} · {e(p["sector"])} · {closes}</p>{tabs}</div></article>''')
    skipped_html = "".join(f"<li><b>{e(r)}</b> {e(w)}</li>" for r, w in skipped) or "<li>None</li>"
    link = run_url()
    approve = (f'<a class="btn" href="{e(link)}">Approve or reject in GitHub</a>' if link
               else '<p class="note">Approve from the workflow run in GitHub Actions.</p>')
    return f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>EAW posts for review · {e(week)}</title>
<style>
:root{{--o:#FD9129;--ink:#0B0B0B;--mut:#5b5b5b;--line:#e6e6e6;--bg:#f6f6f4}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.5 Calibri,Carlito,"Segoe UI",Arial,sans-serif;color:var(--ink);background:var(--bg)}}
header{{background:var(--ink);color:#fff;padding:28px 16px}}header div,main{{max-width:980px;margin:0 auto}}
h1{{margin:0;font-size:28px}}h1 b{{color:var(--o)}}header p{{margin:6px 0 0;color:#cfcfcf}}
main{{padding:20px 16px 60px}}.btn{{display:inline-block;margin:14px 0 0;background:var(--o);color:var(--ink);font-weight:700;padding:12px 18px;border-radius:8px;text-decoration:none}}
article{{display:grid;grid-template-columns:minmax(0,420px) 1fr;gap:20px;background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px;margin:0 0 18px}}
article img{{width:100%;height:auto;border-radius:8px;border:1px solid var(--line)}}
h2{{margin:0;font-size:22px}}.body{{min-width:0}}.meta{{color:var(--mut);margin:2px 0 12px;font-size:14px}}
details{{border-top:1px solid var(--line)}}summary{{cursor:pointer;padding:10px 0;font-weight:700}}summary span{{color:var(--mut);font-weight:400;font-size:13px;margin-left:6px}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.5 inherit;font-family:inherit;margin:0 0 12px;background:var(--bg);padding:12px;border-radius:8px}}
.skip{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px;margin:0 0 18px}}li.sub{{margin-left:18px;color:var(--mut)}}.skip h3{{margin:0 0 6px}}.note{{color:#cfcfcf}}
@media (max-width:720px){{article{{grid-template-columns:1fr}}}}
</style></head><body>
<header><div><h1>EAW job posts · <b>{e(week)}</b></h1>
<p>{len(posts)} post(s) waiting for approval. Nothing is published until one approver clicks Approve.</p>{approve}</div></header>
<main>{"".join(cards) or "<p>No new vacancies this week.</p>"}
{scan_report()}
<section class="skip"><h3>Not included this week</h3><ul>{skipped_html}</ul></section></main></body></html>'''


def summary_md(week, posts, skipped, warnings):
    base = config.pages_url()
    lines = [f"## EAW job posts for {week}", ""]
    if base:
        lines += [f"**[Open the review page]({base}/review/{week}/)** to read each brochure and caption.", ""]
    lines += ["| Ref | Title | Closes | FB / IG / LI chars |", "|---|---|---|---|"]
    lines += [f"| {p['ref']} | {p['title']} | {p['closing_date'] or '-'} | "
              f"{p['caption_chars']['facebook']} / {p['caption_chars']['instagram']} / {p['caption_chars']['linkedin']} |"
              for p in posts]
    if skipped:
        lines += ["", "**Not included:** " + "; ".join(f"{r} ({w})" for r, w in skipped)]
    if warnings:
        lines += ["", "### Warnings"] + [f"- {w}" for w in warnings]
    lines += ["", "Approving queues these posts. They go out at about 10:00 and 14:00 on weekdays, one at a time."]
    return "\n".join(lines)


def linkedin_warning():
    exp = config.env("LINKEDIN_TOKEN_EXPIRES")
    if not exp or config.env("LINKEDIN_REFRESH_TOKEN"):
        return None
    try:
        left = (store.dt.date.fromisoformat(exp) - store.today()).days
    except ValueError:
        return f"LINKEDIN_TOKEN_EXPIRES is not a date: {exp}"
    if left <= 14:
        return (f"LinkedIn access token expires in {left} day(s) ({exp}). "
                "Run tools/linkedin_auth.py and update LINKEDIN_TOKEN and LINKEDIN_TOKEN_EXPIRES.")
    return None


def main(skip):
    warnings = [w for w in [linkedin_warning()] if w]
    ledger = store.load(config.LEDGER, {})
    queue = store.load(config.QUEUE, [])
    tidy_inbox(ledger)
    jobs, bad = source.load()
    warnings += [f"{j.get('_file')}: missing {', '.join(source.problems(j))}" for j in bad]

    picked, skipped = select(jobs, ledger, queue, skip)
    week = week_id()
    tmp = config.ROOT / "out"
    posts = []
    for job in picked:
        job, warn = copywriter.enrich(job)
        if warn:
            warnings.append(warn)
        posts.append(build_post(job, tmp))
    shutil.rmtree(tmp, ignore_errors=True)

    store.save(config.PENDING, {"week": week, "built": store.now().isoformat(timespec="seconds"),
                                "run": run_url(), "posts": posts,
                                "skipped": [{"ref": r, "why": w} for r, w in skipped]})
    page = config.REVIEW / week / "index.html"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(review_page(week, posts, skipped))
    (config.REVIEW / "index.html").write_text(
        f'<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url={week}/">'
        f'<title>Latest EAW review</title><a href="{week}/">Latest review</a>')

    md = summary_md(week, posts, skipped, warnings)
    print(md)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write(md + "\n")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"count={len(posts)}\nweek={week}\n")
    return posts


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip", default="", help="comma-separated refs to leave out this week")
    a = ap.parse_args()
    main({s.strip().upper() for s in re.split(r"[,\s]+", a.skip) if s.strip()})
