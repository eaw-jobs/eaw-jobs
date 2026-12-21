import json, os

from PIL import Image
from pyzbar.pyzbar import decode

import config, store, prepare, approve, post, publishers
from publishers import linkedin
from conftest import sample_jobs, fill_inbox
from fakes import FakeSession

LIVE_SECRETS = {"LIVE": "true", "FB_PAGE_ID": "111", "FB_PAGE_TOKEN": "fbtok", "IG_USER_ID": "222",
                "LINKEDIN_ORG_ID": "333", "LINKEDIN_TOKEN": "litok"}


def build_week(repo):
    fill_inbox(repo, sample_jobs())
    return prepare.main(set())


def test_prepare_builds_posts_and_skips_closing_soon(repo):
    posts = build_week(repo)
    refs = [p["ref"] for p in posts]
    assert refs == ["JHB000386", "JHB000387"]           # JHB000371 closes in 2 days
    pending = store.load(config.PENDING, {})
    assert pending["skipped"][0]["ref"] == "JHB000371"
    for p in posts:
        png = repo / p["image_png"]
        jpg = repo / p["image_jpg"]
        assert Image.open(png).size == (3240, 3240)
        assert Image.open(jpg).size == (1440, 1440) and Image.open(jpg).format == "JPEG"
        qr = decode(Image.open(png))
        assert qr and p["ref"] in qr[0].data.decode()
        assert p["image_url"] == f"https://example.github.io/eaw-jobs/b/{p['ref']}.jpg"
        for net in ("facebook", "instagram", "linkedin"):
            assert (repo / "data/posts" / p["ref"] / f"{net}.txt").read_text().startswith(p["title"])
    ig = (repo / "data/posts/JHB000387/instagram.txt").read_text()
    assert "link in our bio" in ig and "placementpartner.com" not in ig
    page = (repo / "docs/review" / pending["week"] / "index.html").read_text()
    assert "JHB000387" in page and "../../b/JHB000387.jpg" in page


def test_approve_queues_and_records_approver(repo, monkeypatch):
    build_week(repo)
    monkeypatch.setenv("APPROVED_BY", "candice-eaw")
    approve.main()
    queue = store.load(config.QUEUE, [])
    ledger = store.load(config.LEDGER, {})
    assert [q["ref"] for q in queue] == ["JHB000386", "JHB000387"]
    assert ledger["JHB000386"]["approved_by"] == "candice-eaw"
    assert store.load(config.PENDING, {})["posts"] == []
    # a second Wednesday must not pick the same vacancies again
    assert prepare.main(set()) == []


def test_dry_run_changes_nothing(repo, monkeypatch):
    build_week(repo); approve.main()
    before = (config.QUEUE.read_text(), config.LEDGER.read_text())
    fake = FakeSession()
    monkeypatch.setattr(publishers, "session", fake)
    for k, v in LIVE_SECRETS.items():
        if k != "LIVE":
            monkeypatch.setenv(k, v)
    assert post.main() == 0
    assert fake.calls == []
    assert (config.QUEUE.read_text(), config.LEDGER.read_text()) == before


def _patch_sessions(monkeypatch, fake):
    for mod in ("publishers.facebook", "publishers.instagram", "publishers.linkedin"):
        monkeypatch.setattr(f"{mod}.session", fake)


def test_live_post_hits_all_three_networks(repo, monkeypatch):
    build_week(repo); approve.main()
    for k, v in LIVE_SECRETS.items():
        monkeypatch.setenv(k, v)
    fake = FakeSession()
    _patch_sessions(monkeypatch, fake)
    assert post.main() == 0

    urls = [(m, u) for m, u, _ in fake.calls]
    assert ("POST", f"https://graph.facebook.com/{config.GRAPH_VERSION}/111/photos") in urls
    assert ("POST", f"https://graph.facebook.com/{config.GRAPH_VERSION}/222/media") in urls
    assert ("POST", f"https://graph.facebook.com/{config.GRAPH_VERSION}/222/media_publish") in urls
    assert ("PUT", "https://upload.linkedin.example/abc") in urls

    fb = next(kw for m, u, kw in fake.calls if u.endswith("/photos"))
    assert fb["data"]["message"].startswith("Medical Insurance Sales Consultant") and fb["files"]["source"][1] > 100_000
    ig = next(kw for m, u, kw in fake.calls if u.endswith("/222/media"))
    assert ig["data"]["image_url"] == "https://example.github.io/eaw-jobs/b/JHB000386.jpg"
    li = next(kw for m, u, kw in fake.calls if u.endswith("/rest/posts"))
    assert li["json"]["author"] == "urn:li:organization:333"
    assert li["json"]["content"]["media"]["id"] == "urn:li:image:IMG1"
    assert li["headers"]["LinkedIn-Version"] == config.LINKEDIN_VERSION
    assert "{hashtag|\\#|EnergyAtWorkProjects}" in li["json"]["commentary"]

    ledger = store.load(config.LEDGER, {})
    assert ledger["JHB000386"]["status"] == "posted"
    assert set(ledger["JHB000386"]["posts"]) == {"facebook", "instagram", "linkedin"}
    assert [q["ref"] for q in store.load(config.QUEUE, [])] == ["JHB000387"]   # one per run


def test_partial_failure_retries_only_the_failed_network(repo, monkeypatch):
    build_week(repo); approve.main()
    for k, v in LIVE_SECRETS.items():
        monkeypatch.setenv(k, v)
    _patch_sessions(monkeypatch, FakeSession(fail={"linkedin"}))
    assert post.main() == 1                                       # run fails -> GitHub emails
    rec = store.load(config.LEDGER, {})["JHB000386"]
    assert set(rec["posts"]) == {"facebook", "instagram"} and rec["status"] == "partly posted"
    q = store.load(config.QUEUE, [])
    assert [x["ref"] for x in q] == ["JHB000387", "JHB000386"] and q[1]["attempts"] == 1

    monkeypatch.setenv("POSTS_PER_RUN", "2")
    monkeypatch.setattr(config, "POSTS_PER_RUN", 2)
    fake = FakeSession()
    _patch_sessions(monkeypatch, fake)
    assert post.main() == 0
    hosts = [u for m, u, _ in fake.calls if m == "POST"]
    # JHB000387 goes to all three; JHB000386 only retries LinkedIn
    assert sum(u.endswith("/photos") for u in hosts) == 1
    assert sum(u.endswith("/rest/posts") for u in hosts) == 2
    assert store.load(config.LEDGER, {})["JHB000386"]["status"] == "posted"
    assert store.load(config.QUEUE, []) == []


def test_networks_not_set_up_are_skipped_not_failed(repo, monkeypatch):
    build_week(repo); approve.main()
    for k in ("LIVE", "FB_PAGE_ID", "FB_PAGE_TOKEN"):
        monkeypatch.setenv(k, LIVE_SECRETS[k])
    fake = FakeSession()
    _patch_sessions(monkeypatch, fake)
    assert post.main() == 0
    assert all("facebook.com" in u for _, u, _ in fake.calls)
    assert store.load(config.LEDGER, {})["JHB000386"]["status"] == "posted"


def test_closed_vacancy_is_dropped(repo, monkeypatch):
    build_week(repo); approve.main()
    q = store.load(config.QUEUE, [])
    q[0]["closing_date"] = "2020-01-01"
    store.save(config.QUEUE, q)
    for k, v in LIVE_SECRETS.items():
        monkeypatch.setenv(k, v)
    _patch_sessions(monkeypatch, FakeSession())
    post.main()
    assert store.load(config.LEDGER, {})["JHB000386"]["status"] == "expired"


def test_linkedin_little_text():
    s = "Remuneration: R10 000 (plus commission) @EAW [x] *bold* _u_ ~s~ <a> {b} back\\slash\n#HiringNow #SAJobs"
    out = linkedin.to_little_text(s)
    for ch in "()[]*_~<>{}@":
        assert "\\" + ch in out
    assert "back\\\\slash" in out
    assert out.endswith("{hashtag|\\#|HiringNow} {hashtag|\\#|SAJobs}")


def test_linkedin_trims_hashtags_to_fit():
    raw = "x" * 2950 + "\n" + " ".join(f"#Tag{i}" for i in range(20))
    out = linkedin.commentary(raw)
    assert len(out) <= linkedin.MAX_CHARS and out.startswith("x" * 2950)


def test_copywriter_fills_missing_hook(monkeypatch):
    import copywriter
    from fakes import Resp

    class Claude:
        def post(self, url, **kw):
            assert url == "https://api.anthropic.com/v1/messages" and kw["headers"]["x-api-key"] == "k"
            return Resp(200, {"content": [{"type": "text", "text":
                '{"hook": "Call centre pros, read on.", "body": "A busy team.", "closing_line": "Grow with us."}'}]})
    monkeypatch.setattr(copywriter, "session", Claude())
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    job, warn = copywriter.enrich({"ref": "X1", "title": "Agent"})
    assert warn is None and job["hook"] == "Call centre pros, read on."
    # a vacancy that already has a hook is left alone
    job2, _ = copywriter.enrich({"ref": "X2", "hook": "Mine"})
    assert job2["hook"] == "Mine"


def test_github_outputs_written(repo, monkeypatch):
    out, summ = repo / "gh_out", repo / "gh_summary"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summ))
    build_week(repo)
    assert "count=2" in out.read_text() and "week=" in out.read_text()
    assert "Open the review page" in summ.read_text()
