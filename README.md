# EAW job posts

Turns new Energy at Work vacancies into branded brochures and captions, has an EAW
approver sign them off, then posts them to Facebook, Instagram and the LinkedIn
company page. It runs on GitHub Actions, so nobody's PC needs to be switched on.
There is no Metricool subscription.

```
 Recruiters post on Placement Partner as usual (nothing extra to do)
                      │
 Wed 10:00   weekly.yml ─ scan.py ─► reads the jobs board, keeps vacancies new this week
                      │                  └► jobs/inbox/REF.json
                      ▼
                       prepare.py ─► brochure PNG + Instagram JPEG + 3 captions
                      │                  review page on GitHub Pages
                      ▼
             ┌─ EAW approver clicks Approve (GitHub environment "eaw-approval") ─┐
             │  Reject = nothing happens; fix and re-run                         │
             └──────────────────────────► approve.py ─► data/queue.json          │
                                                                                 │
 Weekdays 10:00 + 14:00  daily.yml ─ post.py ─► Facebook · Instagram · LinkedIn ◄┘
                                     one vacancy per run, about 2 a day
```

## What is where

| Path | What it is |
|---|---|
| `prepare.py` | Wednesday build: picks vacancies, renders, writes captions and the review page |
| `approve.py` | Runs only after approval: moves the batch into the posting queue |
| `post.py` | Posts the next queued vacancy; dry run unless the `LIVE` variable is `true` |
| `scan.py` | Reads the jobs board, opens only unseen vacancies, keeps last week's |
| `pp_parse.py` | Reads Placement Partner vacancy pages into the job fields |
| `data/seen.json` | Every vacancy reference the scan has already looked at |
| `publishers/` | Facebook, Instagram and LinkedIn API code |
| `render.py`, `tpl/`, `assets/` | The approved brochure design (Calibri, EAW orange, 20-year badge, QR) |
| `caption.py` | Captions per network (Instagram: no link, points to bio and QR) |
| `copywriter.py` | Optional: Claude writes the hook and intro when `ANTHROPIC_API_KEY` is set |
| `data/ledger.json` | Every vacancy handled: who approved it, where and when it was posted |
| `data/queue.json` | Approved posts waiting to go out |
| `docs/` | Served by GitHub Pages: review pages and the public Instagram images |
| `tools/` | One-off helpers to get the Facebook/Instagram and LinkedIn tokens |
| `tests/` | Full pipeline tests with fake Facebook/Instagram/LinkedIn APIs |

## Safety rails

- Nothing posts until an approver approves in GitHub, and nothing posts at all until the `LIVE` variable is `true`.
- Each network is recorded the moment it succeeds. A failure on one network is retried on the next run without double-posting the others. After 3 failed tries the post is dropped and the run fails, so GitHub emails the owner.
- Vacancies closing within 4 days are not posted, and a queued vacancy that closes before its turn is dropped.
- A network with no secrets set is skipped, not failed, so you can go live on Facebook first and add the others later.
- A vacancy the scan can't read fully (no salary, no requirements) is flagged on the review page and not posted.
- If the jobs board can't be reached or comes back empty, nothing is added and the run says so.

## Running it by hand

Actions tab → **Weekly · scan jobs board and build posts for approval** → Run workflow (you can list refs to skip).
Actions tab → **Daily · post approved jobs** → Run workflow to post the next one now.

Setup steps are in [SETUP.md](SETUP.md).
