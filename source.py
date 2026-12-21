"""Where vacancies come from.

Today: JSON files in jobs/inbox/ — one vacancy per file, written by the
"New vacancy" issue form (intake.py) or dropped in by hand.

Later: when Placement Partner provides a vacancy feed for energy_at_work, add a
loader here that returns the same shape and merge it in load(). pp_parse.py
already maps PP's vacancy-page fields onto this shape.
"""
import json

import config

REQUIRED = ("ref", "title", "sector", "location", "jobtype", "salary", "requirements")


def normalise(job):
    job = {k: (v.strip() if isinstance(v, str) else v) for k, v in job.items()}
    job["ref"] = job.get("ref", "").upper()
    reqs = job.get("requirements") or []
    if isinstance(reqs, str):
        reqs = [r.strip(" -•*\t") for r in reqs.splitlines()]
    job["requirements"] = [r for r in reqs if r]
    return job


def problems(job):
    return [f for f in REQUIRED if not job.get(f)]


def load():
    jobs, bad = [], []
    for f in sorted(config.INBOX.glob("*.json")):
        raw = json.loads(f.read_text())
        for job in raw if isinstance(raw, list) else [raw]:
            job = normalise(job)
            job["_file"] = str(f.relative_to(config.ROOT))
            (bad if problems(job) else jobs).append(job)
    return jobs, bad
