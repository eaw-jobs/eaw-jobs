"""Optional: Claude writes the short hook / intro / closing line for a vacancy.

Only runs when ANTHROPIC_API_KEY is set and the vacancy has no hook of its own.
If anything goes wrong the post simply goes out without those lines; the
approvers still see every word before it is queued.
"""
import json, re

import config
from publishers import session

PROMPT = """You write job-advert copy for Energy at Work Projects (EAW), a South African recruitment agency.
Tone: professional, warm, direct. No hype, no emojis, no exclamation marks, no invented facts.
Only use what is in the vacancy below. Do not mention salary, location or requirements (they appear elsewhere).

Vacancy:
{job}

Return only JSON with three keys:
"hook": one sentence (max 15 words) that speaks to the right candidate,
"body": 2 sentences describing the role and the employer type, as stated in the vacancy,
"closing_line": one sentence on why the role is worth applying for."""


def enrich(job):
    key = config.env("ANTHROPIC_API_KEY")
    if not key or job.get("hook"):
        return job, None
    facts = {k: v for k, v in job.items() if not k.startswith("_")}
    try:
        r = session.post("https://api.anthropic.com/v1/messages", timeout=60, headers={
            "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": config.env("CLAUDE_MODEL", "claude-sonnet-4-5"), "max_tokens": 400,
                  "messages": [{"role": "user", "content": PROMPT.format(job=json.dumps(facts, indent=1))}]})
        r.raise_for_status()
        text = "".join(b.get("text", "") for b in r.json()["content"])
        copy = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        for k in ("hook", "body", "closing_line"):
            if isinstance(copy.get(k), str) and copy[k].strip():
                job[k] = copy[k].strip()
        return job, None
    except Exception as e:                      # never block a run on copywriting
        return job, f"copywriter skipped for {job['ref']}: {type(e).__name__}"
