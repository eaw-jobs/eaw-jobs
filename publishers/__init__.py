"""One module per network. Each exposes:

    configured() -> (bool, reason)      are the secrets for this network present?
    publish(post) -> dict               post it; returns {"id": ..., "url": ...}

`post` is a queue item: ref, title, captions{platform: text}, image_png (repo path),
image_url (public JPEG on GitHub Pages).
"""
import json, requests

TIMEOUT = 60


class PublishError(Exception):
    pass


def check(resp, what):
    """Raise a readable error for any non-2xx response, without echoing tokens."""
    if resp.status_code // 100 == 2:
        return resp
    try:
        body = resp.json()
    except ValueError:
        body = resp.text[:500]
    raise PublishError(f"{what} failed: HTTP {resp.status_code} {json.dumps(body)[:600]}")


session = requests.Session()
session.headers["User-Agent"] = "eaw-social/1.0 (+GitHub Actions)"
