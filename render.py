#!/usr/bin/env python3
"""Render EAW job brochures from Placement Partner vacancy data."""
import json, re, sys, pathlib
import segno
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).parent
TPL = (ROOT / "tpl/brochure.html").read_text()
SCALE = 3          # 1080 CSS canvas rendered at 3240x3240 for crisp output
APPLY_URL = "https://webapp.placementpartner.com/wi/vacancy?id=energy_at_work&vacancy_ref={ref}"
SHOW_BADGE = True  # 20-year anniversary mark - set False when the campaign ends

# ---------- field shaping ----------
def money(s):
    """Split a raw PP salary string into a headline figure and a qualifier line."""
    s = " ".join(str(s).split())
    amounts = re.findall(r"R\s?[\d][\d ,.]*\d", s)
    fmt = lambda a: f"R{int(re.sub(r'[^0-9]','',a)):,}".replace(",", " ")
    period = ""
    for w, lbl in (("Monthly", "/ month"), ("Annually", "/ year"), ("Weekly", "/ week"),
                   ("Hourly", "/ hour"), ("Daily", "/ day")):
        if re.search(w, s, re.I):
            period = lbl
            break
    if not amounts:
        return ("Market related", "" if re.fullmatch(r"market[ -]?related\.?", s, re.I)
                else (s if len(s) < 90 else "Negotiable on experience"))

    # an escalating package ("goes up to X after 3 months") is not a range - don't render it as one
    escalates = bool(re.search(r"increase|goes up|rises|after \d+\s*month", s, re.I))
    if escalates and len(amounts) >= 2:
        main = f"{fmt(amounts[0])} {period}".strip()
        after = re.search(r"after\s+(\d+\s*months?)", s, re.I)
        sub = f"Rises to {fmt(amounts[1])}" + (f" after {after.group(1)}" if after else "")
        if re.search(r"commission", s, re.I):
            sub += " \u00b7 plus commission"
        return (main, sub)

    main = (" \u2013 ".join(fmt(a) for a in amounts[:2]) + (" " + period if period else "")).strip()
    rest = s
    for a in amounts:
        rest = rest.replace(a, "")
    rest = re.sub(r"\b(Monthly|Annually|Weekly|Hourly|Daily)\b", "", rest, flags=re.I)
    rest = re.sub(r"\(\s*\)", "", rest)
    rest = re.sub(r"[\s\-\u2013,]+", " ", rest).strip(" -\u2013,")
    rest = rest[:1].upper() + rest[1:] if rest else "Package as advertised"
    return (main, rest)

def shorten(t, n=88):
    t = " ".join(str(t).split()).rstrip(" .")
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"

def build(job, variant):
    pay_main, pay_sub = money(job["salary"])
    reqs = "".join(f"<li>{shorten(r)}</li>" for r in job["requirements"][:4])
    flag = f'<div class="flag">{job["flag"]}</div>' if job.get("flag") else ""
    lf = ROOT / ("assets/logo_light.png" if variant == "midnight" else "assets/logo.png")
    logo = (f'<img src="{lf.as_uri()}">' if lf.exists()
            else '<span class="dot"></span><span class="wm"><b>energy at work</b><span>projects</span></span>')
    bg = job.get("background")
    bgp = (ROOT / "assets" / bg) if bg else None
    has_bg = bool(bgp and bgp.exists())
    apply_url = job.get("apply_url") or APPLY_URL.format(ref=job["ref"])
    qp = ROOT / "out" / f"qr_{job['ref']}.png"
    qp.parent.mkdir(parents=True, exist_ok=True)
    segno.make(apply_url, error="m").save(str(qp), scale=22, border=1, dark="#0B0B0B", light="#FFFFFF")
    qr = f'<div class="qr"><img src="{qp.as_uri()}"></div>'

    bp = ROOT / "assets/badge20.png"
    badge = f'<div class="badge"><img src="{bp.as_uri()}"></div>' if (SHOW_BADGE and bp.exists()) else ""
    out = TPL
    for k, v in {
        "VARIANT": variant, "LOGO": logo, "FLAG": flag,
        "SECTOR": job["sector"].upper(), "TITLE": job["title"],
        "LOCATION": job["location"], "JOBTYPE": job["jobtype"].title(),
        "PAY_MAIN": pay_main,
        "PAY_SUB_BLOCK": f"<em>{pay_sub}</em>" if pay_sub else "",
        "CLOSING_BLOCK": f'<div class="closing">{job["closing"]}</div>' if job.get("closing") else "",
        "REQS": reqs, "REF": job["ref"],
        "BADGE": badge, "QR": qr,
        "BG_CLASS": " has-bg" if has_bg else "",
        "BG_STYLE": f' style="--bg:url({bgp.as_uri()});--bg-opacity:{job.get("background_opacity",0.35)}"' if has_bg else "",
    }.items():
        out = out.replace("{{" + k + "}}", str(v))
    return out

def render(jobs, variants, outdir):
    outdir = pathlib.Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    made = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1080}, device_scale_factor=SCALE)
        for job in jobs:
            for v in variants:
                f = outdir / f"{job['ref']}_{v}.html"
                f.write_text(build(job, v))
                pg.goto(f.as_uri()); pg.wait_for_selector("[data-ready]")
                png = outdir / f"{job['ref']}_{v}.png"
                pg.screenshot(path=str(png)); made.append(png)
                f.unlink()
        b.close()
    return made

if __name__ == "__main__":
    jobs = json.loads(pathlib.Path(sys.argv[1]).read_text())
    vs = sys.argv[2].split(",") if len(sys.argv) > 2 else ["midnight"]
    for p in render(jobs, vs, ROOT / "out"):
        print(p)
