"""Small JSON stores committed back to the repo after every change.

ledger.json   ref -> what happened to that vacancy (queued, posted per platform)
pending.json  this week's batch, waiting for an approver
queue.json    approved posts, drip-fed by the daily workflow
"""
import json, re, datetime as dt
from zoneinfo import ZoneInfo

import config

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def load(path, default):
    return json.loads(path.read_text()) if path.exists() and path.read_text().strip() else default


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False, sort_keys=isinstance(data, dict)) + "\n")


def now():
    return dt.datetime.now(ZoneInfo(config.TZ))


def today():
    return now().date()


def closing_date(job):
    """'Applications close 30 September 2026' / '30 Sep 2026' / '2026-09-30' -> date"""
    s = job.get("closing_date") or job.get("closing") or ""
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return dt.date(*map(int, m.groups()))
    m = re.search(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\s+(\d{4})", s)
    if not m:
        return None
    d, mon, y = m.groups()
    mi = MONTHS.get(mon.lower()[:3])
    try:
        return dt.date(int(y), mi, int(d)) if mi else None
    except ValueError:
        return None


def days_left(job, on=None):
    cd = closing_date(job)
    return None if cd is None else (cd - (on or today())).days
