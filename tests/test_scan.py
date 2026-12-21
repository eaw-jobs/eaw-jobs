import json, re

import config, store, scan, pp_parse, prepare
from pp_fixtures import site


def fetcher(board_html, pages, log):
    def fetch(url):
        log.append(url)
        if url == pp_parse.BOARD:
            return board_html
        return pages[re.search(r"vacancy_ref=([A-Za-z0-9_-]+)", url).group(1)]
    return fetch


def test_scan_finds_only_last_weeks_vacancies(repo):
    board, pages = site(store.today())
    log = []
    r = scan.scan(fetcher(board, pages, log))
    assert r["on_board"] == ["JHB000410", "JHB000411", "JHB000390", "JHB000412"]   # -MO suffix stripped, no dupes
    assert [n.split()[0] for n in r["new"]] == ["JHB000410", "JHB000412"]
    assert r["incomplete"][0].startswith("JHB000411") and "salary" in r["incomplete"][0]
    assert r["old"][0].startswith("JHB000390")
    job = json.loads((repo / "jobs/inbox/JHB000410.json").read_text())
    assert job["title"] == "Outbound Sales Agent x5" and job["sector"] == "Insurance"
    assert job["requirements"][:2] == ["Matric certificate", "RE5 qualification"]
    assert job["closing"].startswith("Applications close") and "short-term insurer" in job["advert"]
    assert not (repo / "jobs/inbox/JHB000390.json").exists()
    assert len(log) == 5                                           # board + 4 vacancy pages


def test_second_scan_opens_nothing_already_seen(repo):
    board, pages = site(store.today())
    scan.scan(fetcher(board, pages, []))
    log = []
    r = scan.scan(fetcher(board, pages, log))
    assert log == [pp_parse.BOARD] and r["new"] == []


def test_posted_vacancies_are_not_reopened(repo):
    board, pages = site(store.today())
    store.save(config.LEDGER, {"JHB000410": {"status": "posted"}})
    store.save(scan.SEEN, {"JHB000999": {"first_seen": "2020-01-01"}})     # not first run
    log = []
    scan.scan(fetcher(board, pages, log))
    assert not any("JHB000410" in u for u in log)
    assert "JHB000999" not in store.load(scan.SEEN, {})                    # pruned: gone >90 days


def test_empty_board_adds_nothing_and_warns(repo):
    r = scan.scan(fetcher("<html><body>Maintenance</body></html>", {}, []))
    assert r["new"] == [] and "no vacancies" in r["errors"][0]


def test_scan_feeds_prepare(repo):
    board, pages = site(store.today())
    scan.scan(fetcher(board, pages, []))
    (config.DATA / "last_scan.md").write_text(scan.summary(scan.scan(fetcher(board, pages, []))))
    posts = prepare.main(set())
    assert [p["ref"] for p in posts] == ["JHB000410", "JHB000412"]          # incomplete one held back
    page = next((repo / "docs/review").glob("*-W*/index.html")).read_text()
    assert "Jobs board scan" in page
