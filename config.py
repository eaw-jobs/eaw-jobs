"""Settings, read from the environment so GitHub repo variables/secrets drive everything.

Secrets (Settings > Secrets and variables > Actions > Secrets):
  FB_PAGE_ID, FB_PAGE_TOKEN          Facebook page + never-expiring page token
  IG_USER_ID                         Instagram business account id (uses FB_PAGE_TOKEN)
  LINKEDIN_ORG_ID, LINKEDIN_TOKEN    company page id + access token, or instead of the token:
  LINKEDIN_CLIENT_ID, LINKEDIN_CLIENT_SECRET, LINKEDIN_REFRESH_TOKEN
  ANTHROPIC_API_KEY                  optional: Claude writes the hook/intro copy

Variables (same page, Variables tab):
  LIVE                 "true" to really post. Anything else = dry run (logs only)
  PAGES_URL            e.g. https://eaw-social.github.io/eaw-jobs  (no trailing slash)
  PLATFORMS            default "facebook,instagram,linkedin"
  POSTS_PER_RUN        default 1 (the daily workflow runs twice a weekday -> ~2 a day)
  MAX_PER_WEEK         default 10
  MIN_DAYS_LEFT        default 4
  LINKEDIN_TOKEN_EXPIRES  YYYY-MM-DD, only when using a plain 60-day token
"""
import os, pathlib

ROOT = pathlib.Path(__file__).resolve().parent
DATA = ROOT / "data"
POSTS = DATA / "posts"            # captions per vacancy
DOCS = ROOT / "docs"              # served by GitHub Pages
IMAGES = DOCS / "b"               # public brochure images
REVIEW = DOCS / "review"          # weekly review pages for the approvers
INBOX = ROOT / "jobs" / "inbox"   # new vacancies waiting to be picked up
DONE = ROOT / "jobs" / "done"

LEDGER = DATA / "ledger.json"
PENDING = DATA / "pending.json"
QUEUE = DATA / "queue.json"


def env(name, default=""):
    v = os.environ.get(name, "")
    return v.strip() if v.strip() else default


def live():
    return env("LIVE").lower() == "true"


def platforms():
    return [p.strip() for p in env("PLATFORMS", "facebook,instagram,linkedin").split(",") if p.strip()]


def pages_url():
    return env("PAGES_URL").rstrip("/")


POSTS_PER_RUN = int(env("POSTS_PER_RUN", "1"))
MAX_PER_WEEK = int(env("MAX_PER_WEEK", "10"))
MIN_DAYS_LEFT = int(env("MIN_DAYS_LEFT", "4"))
GRAPH_VERSION = env("GRAPH_VERSION", "v24.0")
LINKEDIN_VERSION = env("LINKEDIN_VERSION", "202611")
TZ = "Africa/Johannesburg"
