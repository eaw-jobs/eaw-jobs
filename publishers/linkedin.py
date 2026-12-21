"""LinkedIn company page post via the Posts + Images APIs (Community Management API).

Needs w_organization_social, granted only once LinkedIn approves the developer app
for the Community Management API, and the authorising person must be an admin or
content admin of the EAW page.

Tokens: either LINKEDIN_TOKEN (lasts 60 days, renew by hand with tools/linkedin_auth.py)
or LINKEDIN_CLIENT_ID + LINKEDIN_CLIENT_SECRET + LINKEDIN_REFRESH_TOKEN, in which
case a fresh access token is fetched on every run.
"""
import re

import config
from . import session, check, TIMEOUT, PublishError

API = "https://api.linkedin.com/rest"
OAUTH = "https://www.linkedin.com/oauth/v2/accessToken"
MAX_CHARS = 3000
# LinkedIn's "little text" format treats these as markup; plain text must escape them
RESERVED = "\\|{}@[]()<>#*_~"
HASHTAG = re.compile(r"(?<![\w&/])#([A-Za-z][A-Za-z0-9_]*)")


def configured():
    has_token = config.env("LINKEDIN_TOKEN") or all(
        config.env(k) for k in ("LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_REFRESH_TOKEN"))
    missing = [] if config.env("LINKEDIN_ORG_ID") else ["LINKEDIN_ORG_ID"]
    if not has_token:
        missing.append("LINKEDIN_TOKEN (or the refresh-token trio)")
    return (not missing, f"missing {', '.join(missing)}" if missing else "")


def _escape(s):
    return "".join("\\" + c if c in RESERVED else c for c in s)


def to_little_text(text):
    """Escape reserved characters and turn #Tags into real LinkedIn hashtags."""
    out, last = [], 0
    for m in HASHTAG.finditer(text):
        out.append(_escape(text[last:m.start()]))
        out.append("{hashtag|\\#|" + m.group(1) + "}")
        last = m.end()
    out.append(_escape(text[last:]))
    return "".join(out)


def commentary(raw):
    """Little-text version of the caption, under LinkedIn's limit.
    Trailing hashtags are dropped one at a time until it fits."""
    text = raw.rstrip()
    while len(to_little_text(text)) > MAX_CHARS:
        head, _, last = text.rpartition("\n")
        words = last.split()
        if not words or not all(HASHTAG.fullmatch(w) for w in words):
            raise PublishError(f"LinkedIn caption is too long ({len(to_little_text(text))} "
                               f"characters after formatting; the limit is {MAX_CHARS})")
        text = head + ("\n" + " ".join(words[:-1]) if len(words) > 1 else "")
    return to_little_text(text)


def access_token():
    if config.env("LINKEDIN_REFRESH_TOKEN"):
        r = session.post(OAUTH, data={
            "grant_type": "refresh_token",
            "refresh_token": config.env("LINKEDIN_REFRESH_TOKEN"),
            "client_id": config.env("LINKEDIN_CLIENT_ID"),
            "client_secret": config.env("LINKEDIN_CLIENT_SECRET")}, timeout=TIMEOUT)
        return check(r, "LinkedIn token refresh").json()["access_token"]
    return config.env("LINKEDIN_TOKEN")


def publish(post):
    org = f"urn:li:organization:{config.env('LINKEDIN_ORG_ID')}"
    token = access_token()
    h = {"Authorization": f"Bearer {token}", "LinkedIn-Version": config.LINKEDIN_VERSION,
         "X-Restli-Protocol-Version": "2.0.0", "Content-Type": "application/json"}

    # 1. register the image upload
    r = session.post(f"{API}/images?action=initializeUpload", headers=h, timeout=TIMEOUT,
                     json={"initializeUploadRequest": {"owner": org}})
    v = check(r, "LinkedIn image upload start").json()["value"]

    # 2. send the bytes
    img = config.ROOT / post["image_png"]
    with open(img, "rb") as fh:
        r = session.put(v["uploadUrl"], data=fh, timeout=TIMEOUT * 2,
                        headers={"Authorization": f"Bearer {token}", "Content-Type": "image/png"})
    check(r, "LinkedIn image upload")

    # 3. the post itself
    body = {
        "author": org,
        "commentary": commentary(post["captions"]["linkedin"]),
        "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [],
                         "thirdPartyDistributionChannels": []},
        "content": {"media": {"id": v["image"], "altText": f"{post['title']} - EAW job brochure"}},
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    r = check(session.post(f"{API}/posts", headers=h, json=body, timeout=TIMEOUT), "LinkedIn post")
    urn = r.headers.get("x-restli-id", "")
    return {"id": urn, "url": f"https://www.linkedin.com/feed/update/{urn}/" if urn else ""}
