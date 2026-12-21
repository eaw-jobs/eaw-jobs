"""Instagram feed post via the Instagram Graph API (business account linked to the FB page).

Instagram only accepts an image by public URL, and only JPEG. prepare.py writes a
JPEG copy into docs/b/, which GitHub Pages serves. Flow: create a media container,
wait until Instagram has fetched and processed it, then publish it.
"""
import time

import config
from . import session, check, TIMEOUT, PublishError

GRAPH = "https://graph.facebook.com"
POLL_SECONDS, POLL_TRIES = 5, 24        # wait up to two minutes for processing


def configured():
    missing = [k for k in ("IG_USER_ID", "FB_PAGE_TOKEN") if not config.env(k)]
    if not config.pages_url():
        missing.append("PAGES_URL variable")
    return (not missing, f"missing {', '.join(missing)}" if missing else "")


def _image_reachable(url):
    try:
        r = session.head(url, timeout=20, allow_redirects=True)
        return r.status_code == 200 and "image" in r.headers.get("content-type", "")
    except Exception:
        return False


def publish(post):
    ig, token = config.env("IG_USER_ID"), config.env("FB_PAGE_TOKEN")
    url = post["image_url"]
    if not _image_reachable(url):
        raise PublishError(f"Instagram needs a public image and {url} is not reachable yet "
                           "(GitHub Pages may still be deploying, or Pages is off)")
    base = f"{GRAPH}/{config.GRAPH_VERSION}"
    r = session.post(f"{base}/{ig}/media",
                     data={"image_url": url, "caption": post["captions"]["instagram"],
                           "access_token": token}, timeout=TIMEOUT)
    container = check(r, "Instagram media container").json()["id"]

    for _ in range(POLL_TRIES):
        s = check(session.get(f"{base}/{container}",
                              params={"fields": "status_code,status", "access_token": token},
                              timeout=TIMEOUT), "Instagram status").json()
        code = s.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise PublishError(f"Instagram could not process the image: {s.get('status')}")
        time.sleep(POLL_SECONDS)
    else:
        raise PublishError("Instagram took too long to process the image")

    r = session.post(f"{base}/{ig}/media_publish",
                     data={"creation_id": container, "access_token": token}, timeout=TIMEOUT)
    media_id = check(r, "Instagram publish").json()["id"]
    link = check(session.get(f"{base}/{media_id}",
                             params={"fields": "permalink", "access_token": token},
                             timeout=TIMEOUT), "Instagram permalink").json().get("permalink", "")
    return {"id": media_id, "url": link}
