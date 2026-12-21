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
    # only the board, plus the one vacancy that couldn't be read fully last time (retried)
    assert log == [pp_parse.BOARD, pp_parse.VACANCY.format(ref="JHB000411")] and r["new"] == []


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


LIVE_LAYOUT = """<html><body><div class="job-spec">
<h1 id="job_spec_title">Personal Lines Sales Consultant</h1>
<div><span class="pp-date">17 Dec 2026</span> - <span class="pp-date">16 Jan 2027</span></div>
<div class="ribbon">Fixed Term Contract</div>
<div class="job-spec-field"><span class="job-spec-label"><i class="icon-ref"></i></span><span class="job-spec-value">JHB000416</span></div>
<div class="job-spec-field"><span class="job-spec-label"><i class="icon-sector"></i></span><span class="job-spec-value">Insurance</span></div>
<div class="job-spec-field"><span class="job-spec-label"><i class="icon-map"></i></span><span class="job-spec-value">Gauteng , JHB - Northern Suburbs</span></div>
<div class="job-spec-field"><span class="job-spec-label"><i class="icon-pay"></i></span><span class="job-spec-value">R 6500 Monthly Basic Plus Commission</span></div>
<p>🚀 WE'RE HIRING | SALES CONSULTANT – PERSONAL LINES 🚀</p>
<p><strong>Key Responsibilities</strong></p><p>Sales &amp; Business Development</p>
<ul><li>Ensure clients meet underwriting and insurability requirements before concluding sales.</li></ul>
<p>Quality &amp; Performance</p><ul><li>Effectively manage your sales pipeline and CRM system.</li></ul>
<p><strong>Minimum Requirements</strong></p><p>Qualifications</p>
<ul><li>FAIS-recognised qualification (NQF Level 4 or higher).</li><li>RE5 Representative (Essential).</li></ul>
<p>Experience</p><ul><li>Minimum 2 years' proven sales experience within short-term insurance.</li>
<li>2–5 years' experience selling Personal Lines insurance products.</li></ul>
<p>What We're Looking For</p><ul><li>Strong consultative sales and negotiation skills.</li></ul>
</div></body></html>"""


def test_live_layout_unlabelled_header():
    job = pp_parse.parse(LIVE_LAYOUT, "JHB000416")
    assert job["sector"] == "Insurance"
    assert job["location"] == "Gauteng, JHB - Northern Suburbs"
    assert job["salary"] == "R 6500 Monthly Basic Plus Commission"
    assert job["jobtype"] == "Fixed Term Contract"
    assert job["flag"] == ""                                   # "sales pipeline" in the body is not a flag
    assert job["requirements"][:3] == ["FAIS-recognised qualification (NQF Level 4 or higher).",
                                       "Minimum 2 years' proven sales experience within short-term insurance.",
                                       "Strong consultative sales and negotiation skills."]
    assert not any("underwriting" in r for r in job["requirements"])


def test_header_text_from_live_run():
    """The exact page text the first live scan saw (JHB000416, 21 Dec 2026)."""
    text = ("Personal Lines Sales Consultant 17 Dec 2026 - 16 Jan 2027 Fixed Term Contract JHB000416 "
            "Insurance Gauteng , JHB - Northern Suburbs R 6500 Monthly Basic Plus Commission 🚀 WE'RE HIRING")
    h = pp_parse._header_fields(text, "JHB000416")
    assert (h["jobtype"], h["sector"], h["location"], h["salary"]) == (
        "Fixed Term Contract", "Insurance", "Gauteng, JHB - Northern Suburbs",
        "R 6500 Monthly Basic Plus Commission")
