# Setup

Do these in order. Steps 1–3 get Facebook and Instagram working. Step 4 (LinkedIn)
needs LinkedIn's approval, which can take weeks, so start it on day one.

You never paste a password or token into a chat or a document. Tokens go only into
GitHub's encrypted secrets.

---

## 1. GitHub (about 20 minutes)

1. Create a GitHub account for the system, e.g. `eaw-social` (use an EAW mailbox if
   you can, so it survives staff changes). Turn on two-factor authentication.
2. Create a **public** repository, e.g. `eaw-jobs`, and upload everything in this folder.
   It has to be public: the free approval button and free GitHub Pages both need it.
   Nothing secret lives in the repo. Job ads are public anyway, and tokens go in secrets.
3. **Settings → Actions → General → Workflow permissions:** choose *Read and write*.
4. **Settings → Pages → Source:** choose *GitHub Actions*.
5. **Settings → Environments → New environment `eaw-approval`:**
   - tick *Required reviewers* and add the two EAW approvers' GitHub usernames
     (each needs a free GitHub account; either one can approve)
   - *Deployment branches:* `main` only
6. **Settings → Secrets and variables → Actions → Variables:**

   | Variable | Value |
   |---|---|
   | `LIVE` | `false` for now |
   | `PAGES_URL` | `https://<account>.github.io/<repo>`, e.g. `https://eaw-social.github.io/eaw-jobs` |

7. **Actions tab:** enable workflows if GitHub asks.

**Test:** Actions → *Weekly* → Run workflow. The first step scans the jobs board.
Open the run: the summary lists every vacancy on the board and which ones are new.
You get a review page link, and the approvers get an email asking them to review.
The very first scan marks all existing vacancies as already seen and only takes
those advertised in the last 7 days, so old vacancies don't all go out at once.

## 2. Meta app for Facebook and Instagram (about 45 minutes)

You need to be an admin of the EAW Facebook page. The EAW Instagram must be a
**Business** (or Creator) account linked to that page. René's handover covers this.

1. Go to developers.facebook.com → My Apps → Create app → type **Business**, and link it to EAW's Business portfolio.
2. Add the use cases for managing a Page and publishing to Instagram.
3. **App settings → Basic:** add a privacy policy URL (EAW's privacy page), an icon and a category.
4. **Switch the app to Live.** Posts made while the app is in Development mode are
   only visible to the app's own admins. In Live mode the app keeps standard access
   for people with a role on it, and that's enough to post to EAW's own page.
   Business verification of EAW may be requested here.
5. **Tools → Graph API Explorer:** pick the app and *Get User Access Token* with
   `pages_show_list, pages_read_engagement, pages_manage_posts, instagram_basic,
   instagram_content_publish, business_management`.
6. On your own computer: `pip install requests`, then `python3 tools/meta_token.py`.
   Paste in the App ID, App secret and that token. It prints three values.
7. GitHub → **Secrets**: add `FB_PAGE_ID`, `FB_PAGE_TOKEN`, `IG_USER_ID`.

If Meta won't grant `pages_manage_posts` or `instagram_content_publish` without App
Review, submit them for review in the app dashboard. Use case: "EAW publishes its own
job adverts to its own Facebook page and Instagram account". Attach a short screen
recording of a post going out from the Daily workflow. Until review passes, keep
`LIVE` = `false` and post from the review page by hand (see step 4's interim note).

## 3. First live test on Facebook and Instagram

1. Set `PLATFORMS` = `facebook,instagram` (variable).
2. Set `LIVE` = `true`.
3. Actions → *Daily* → Run workflow. The next approved vacancy goes out. Check it on both networks.
4. The run summary lists each post's link. `data/ledger.json` records it too.

## 4. LinkedIn company page (start now; approval can take weeks)

LinkedIn only allows company-page posting through its **Community Management API**,
and only grants that to registered businesses. It has to be EAW's application.

1. At developer.linkedin.com, create an app owned by the **EAW company page**. Use an
   EAW business email, not Gmail.
2. A super admin of the EAW page verifies the app (LinkedIn sends them a link).
3. **Products → Community Management API → Request access.** Fill in EAW's legal name,
   registered address, website and privacy policy. Use case: "Publishing our own job
   adverts to our own company page".
4. When approved (Development tier first, then Standard):
   - **Auth → Authorized redirect URLs:** add `http://localhost:8765/callback`
   - Signed in to LinkedIn as an EAW page admin, run `python3 tools/linkedin_auth.py`
5. GitHub → **Secrets**: `LINKEDIN_ORG_ID` (the number in the page's admin URL) and
   `LINKEDIN_TOKEN`. If it printed a refresh token, also add `LINKEDIN_REFRESH_TOKEN`,
   `LINKEDIN_CLIENT_ID` and `LINKEDIN_CLIENT_SECRET`. That renews the token by itself.
6. Without a refresh token, set the variable `LINKEDIN_TOKEN_EXPIRES` to the date it
   printed. The weekly run warns you 14 days before it expires; re-run step 4 then.
7. Set `PLATFORMS` back to `facebook,instagram,linkedin`.

**Until LinkedIn approves:** Facebook and Instagram post automatically. For LinkedIn,
open that week's review page, copy the LinkedIn caption, save the brochure image, and
post it on the EAW page by hand. That's about two minutes per vacancy, with no extra tool.

## 5. Optional: Claude writes the hook lines

Add the secret `ANTHROPIC_API_KEY` (from console.anthropic.com, billed per use; a few
cents a week at this volume). Vacancies without their own hook get one written for
them. The approvers still read every word before anything is queued.

## 6. How new vacancies are found

Nobody loads anything. Recruiters keep posting on Placement Partner as they do now.

Every Wednesday the scan reads the EAW jobs board (Placement Partner's board for
`energy_at_work`, which is what eaw.co.za shows) and opens only references it has
never seen. It keeps those advertised in the last 7 days (`LOOKBACK_DAYS`) and builds
posts from them. Anything it can't read fully, for example a vacancy with no salary
on it, is listed under "Need a fix" on the review page and isn't posted.

**One thing to sort out with Placement Partner:** their site asks automated tools not
to read it (robots.txt). The scan is light (one visit a week, a few seconds between
pages, clearly named) and only reads EAW's own public vacancies. Even so, EAW should
email support@parallel.co.za, tell them about the weekly check, and ask either for an
OK or for a vacancy feed. If they provide a feed, Claude swaps the scan over to it.

To add a vacancy by hand (rarely needed): put a `REF.json` file in `jobs/inbox/`, in
the same shape as the files the scan writes.

---

## Settings reference

| Variable | Default | Meaning |
|---|---|---|
| `LIVE` | – | `true` to really post |
| `PLATFORMS` | `facebook,instagram,linkedin` | Which networks to post to |
| `POSTS_PER_RUN` | `1` | Vacancies per run (2 runs per weekday) |
| `MAX_PER_WEEK` | `10` | Cap on each Wednesday batch; the rest wait a week |
| `MIN_DAYS_LEFT` | `4` | Don't post vacancies closing sooner than this |
| `LOOKBACK_DAYS` | `7` | How far back the scan treats a vacancy as new |
| `GRAPH_VERSION` | `v24.0` | Facebook Graph API version |
| `LINKEDIN_VERSION` | `202611` | LinkedIn API version (YYYYMM); LinkedIn retires versions after about a year |
| `CLAUDE_MODEL` | `claude-sonnet-4-5` | Model used by the optional copywriter |

Schedules are in `.github/workflows/` (GitHub uses UTC; SAST is UTC+2).
GitHub can pause scheduled workflows in a public repo after 60 days without activity.
If the Wednesday run stops appearing, re-enable the workflows on the Actions tab.
