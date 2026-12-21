#!/usr/bin/env python3
"""Generate EAW post captions from Placement Partner vacancy data.

Mirrors the structure EAW already uses on LinkedIn: headline block, note,
hook, body, requirements, apply link, standard disclaimer, contact block,
FSP line, hashtags. Two variants, because Instagram allows no clickable links.
"""
import json, re, sys, pathlib
from render import money, APPLY_URL

CONTACT = ("For enquiries:\n"
           "\U0001F4DE 011 793 6780\n"
           "\U0001F310 www.eaw.co.za\n"
           "\U0001F4E7 info@eaw.co.za")
FSP = "Energy at Work Projects – Authorised FSP #52223"
DISCLAIMER = ("\U0001F4E5 Suitable candidates will be contacted. If you do not hear from us "
              "within 2 weeks, please consider your application unsuccessful.")

CORE_TAGS = ["EnergyAtWorkProjects", "EAWP", "TalentExperts", "HumanTouch",
             "PassionForPeople", "SACompanies", "SABusiness"]

SECTOR_TAGS = {
    "insurance":          ["InsuranceJobs", "ShortTermInsurance", "FAIS"],
    "healthcare":         ["HealthcareJobs", "MedicalAid", "MedicalInsurance"],
    "financial services": ["BankingJobs", "FinancialServices", "FAIS"],
    "engineering":        ["EngineeringJobs", "RenewableEnergy", "ECSA"],
    "logistics":          ["LogisticsJobs", "DriverJobs", "SupplyChain"],
    "it":                 ["ITJobs", "TechJobs"],
}

PROVINCE_TAGS = {
    "gauteng":       ["GautengJobs", "JohannesburgJobs"],
    "western cape":  ["WesternCapeJobs", "CapeTownJobs"],
    "kwazulu":       ["KZNJobs", "DurbanJobs"],
    "eastern cape":  ["EasternCapeJobs"],
    "free state":    ["FreeStateJobs"],
}

ROLE_TAGS = [
    (r"sales|consultant",      ["SalesJobs", "SalesCareers"]),
    (r"bank",                  ["BankingJobs"]),
    (r"driver|logistic",       ["DriverJobs"]),
    (r"engineer|technician",   ["EngineeringJobs"]),
    (r"manager|head of|lead",  ["ManagementJobs"]),
    (r"admin|clerk|assistant", ["AdminJobs"]),
]


def hashtags(job, limit):
    tags = list(CORE_TAGS)
    sector = job["sector"].lower()
    for key, vals in SECTOR_TAGS.items():
        if key in sector:
            tags += vals
            break
    loc = job["location"].lower()
    for key, vals in PROVINCE_TAGS.items():
        if key in loc:
            tags += vals
            break
    title = job["title"].lower()
    for pattern, vals in ROLE_TAGS:
        if re.search(pattern, title):
            tags += vals
    tags.append("HiringNow")
    seen, out = set(), []
    for t in tags:
        if t.lower() not in seen:
            seen.add(t.lower())
            out.append("#" + t)
    return " ".join(out[:limit])


def pay_line(job):
    main, sub = money(job["salary"])
    return f"Remuneration: {main}" + (f"\n{sub}" if sub else "")


def build(job, platform):
    ig = platform == "instagram"
    url = job.get("apply_url") or APPLY_URL.format(ref=job["ref"])
    parts = [f"{job['title']}",
             f"Location: {job['location']}",
             pay_line(job),
             f"Reference: {job['ref']}"]
    head = "\n".join(parts)

    blocks = [head]
    if job.get("note"):
        blocks.append(f"Please note: {job['note']}")
    if job.get("hook"):
        blocks.append(job["hook"])
    if job.get("body"):
        blocks.append(job["body"])

    reqs = "\n".join("✅ " + r.rstrip(".") for r in job["requirements"][:6])
    blocks.append("What we're looking for:\n" + reqs)

    if job.get("closing_line"):
        blocks.append(job["closing_line"])

    if ig:
        # Instagram captions carry no clickable links - point at the bio and the QR instead
        blocks.append("\U0001F517 Apply via the link in our bio, or scan the QR code on the image.")
    else:
        blocks.append(f"\U0001F517 Apply now:\n{url}")

    # Instagram rewards a long tag list; Facebook reads as spammy past ~10
    limit = {"instagram": 28, "facebook": 10}.get(platform, 14)
    blocks += [DISCLAIMER, CONTACT, FSP, hashtags(job, limit)]
    return "\n\n".join(blocks)


if __name__ == "__main__":
    jobs = json.loads(pathlib.Path(sys.argv[1]).read_text())
    outdir = pathlib.Path("out/captions"); outdir.mkdir(parents=True, exist_ok=True)
    for job in jobs:
        for platform, label in (("linkedin", "LinkedIn + Facebook"), ("instagram", "Instagram")):
            text = build(job, platform)
            f = outdir / f"{job['ref']}_{platform}.txt"
            f.write_text(text)
            print(f"{job['ref']} {label:20} {len(text):5} chars  {text.count('#')} hashtags")
