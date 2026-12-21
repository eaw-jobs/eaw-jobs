"""Facebook page photo post via the Graph API.

Needs a page access token with pages_manage_posts (plus pages_read_engagement,
pages_show_list). A page token taken from a long-lived user token does not expire.
The image is uploaded as a file, so it does not need to be public first.
"""
import pathlib

import config
from . import session, check, TIMEOUT, PublishError

GRAPH = "https://graph.facebook.com"


def configured():
    missing = [k for k in ("FB_PAGE_ID", "FB_PAGE_TOKEN") if not config.env(k)]
    return (not missing, f"missing {', '.join(missing)}" if missing else "")


def publish(post):
    page, token = config.env("FB_PAGE_ID"), config.env("FB_PAGE_TOKEN")
    img = config.ROOT / post["image_png"]
    if not img.exists():
        raise PublishError(f"brochure missing: {post['image_png']}")
    with open(img, "rb") as fh:
        r = session.post(f"{GRAPH}/{config.GRAPH_VERSION}/{page}/photos",
                         data={"message": post["captions"]["facebook"], "published": "true",
                               "access_token": token},
                         files={"source": (pathlib.Path(img).name, fh, "image/png")},
                         timeout=TIMEOUT)
    data = check(r, "Facebook photo post").json()
    post_id = data.get("post_id") or data.get("id")
    return {"id": post_id, "url": f"https://www.facebook.com/{post_id}"}
