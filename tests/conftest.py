import json, pathlib, sys, datetime as dt
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config  # noqa: E402


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """Point every data path at a scratch folder so tests never touch the real repo data."""
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "DATA", tmp_path / "data")
    monkeypatch.setattr(config, "POSTS", tmp_path / "data/posts")
    monkeypatch.setattr(config, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(config, "IMAGES", tmp_path / "docs/b")
    monkeypatch.setattr(config, "REVIEW", tmp_path / "docs/review")
    monkeypatch.setattr(config, "INBOX", tmp_path / "jobs/inbox")
    monkeypatch.setattr(config, "DONE", tmp_path / "jobs/done")
    monkeypatch.setattr(config, "LEDGER", tmp_path / "data/ledger.json")
    monkeypatch.setattr(config, "PENDING", tmp_path / "data/pending.json")
    monkeypatch.setattr(config, "QUEUE", tmp_path / "data/queue.json")
    import scan
    monkeypatch.setattr(scan, "SEEN", tmp_path / "data/seen.json")
    for k in ("LIVE", "FB_PAGE_ID", "FB_PAGE_TOKEN", "IG_USER_ID", "LINKEDIN_ORG_ID", "LINKEDIN_TOKEN",
              "LINKEDIN_REFRESH_TOKEN", "ANTHROPIC_API_KEY", "PAGES_URL", "GITHUB_STEP_SUMMARY",
              "GITHUB_OUTPUT", "LINKEDIN_TOKEN_EXPIRES", "APPROVED_BY", "PLATFORMS"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PAGES_URL", "https://example.github.io/eaw-jobs")
    return tmp_path


def sample_jobs(days_ahead=(30, 30, 2)):
    jobs = json.loads((ROOT / "tests/sample_jobs.json").read_text())
    today = dt.date.today()
    for job, d in zip(jobs, days_ahead):
        cd = today + dt.timedelta(days=d)
        job["closing"] = f"Applications close {cd.day} {cd:%B %Y}"
    return jobs


def fill_inbox(repo, jobs):
    inbox = repo / "jobs/inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    for j in jobs:
        (inbox / f"{j['ref']}.json").write_text(json.dumps(j))
