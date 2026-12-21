"""Placement Partner-style HTML for tests, built around the label/value markup PP uses."""
import datetime as dt

BOARD_ROW = ('<div class="vacancy"><a href="vacancy?id=energy_at_work&vacancy_ref={ref}">{title}</a>'
             '<a href="application_form.php?id=energy_at_work&vacancy_ref={ref}-MO">Apply</a></div>')


def board(jobs):
    return "<html><body>" + "".join(BOARD_ROW.format(**j) for j in jobs) + "</body></html>"


def vacancy(ref, title, posted, closes, salary="R 12000 Monthly Basic Plus Commission",
            sector="Insurance", reqs=("Matric certificate", "RE5 qualification",
                                      "Two years short-term insurance sales")):
    f = lambda d: f"{d.day} {d:%b %Y}"
    sal = (f'<div class="job-spec-field"><span class="job-spec-label">Salary:</span>'
           f'<span class="job-spec-value">{salary}</span></div>') if salary else ""
    return f"""<html><body><div class="job-spec">
<h1 id="job_spec_title">{title}</h1>
<span class="pp-date">{f(posted)}</span> - <span class="pp-date">{f(closes)}</span>
<div class="ribbon">Permanent</div>
<div class="job-spec-field"><span class="job-spec-label">Reference:</span><span class="job-spec-value">{ref}</span></div>
<div class="job-spec-field"><span class="job-spec-label">Job Sector:</span><span class="job-spec-value">{sector}</span></div>
<div class="job-spec-field"><span class="job-spec-label">Region:</span><span class="job-spec-value">Gauteng, Johannesburg</span></div>
<div class="job-spec-field"><span class="job-spec-label">Vacancy Type:</span><span class="job-spec-value">Permanent</span></div>
{sal}
<p>Our client, a leading short-term insurer, is growing its outbound sales team.</p>
<h3>Minimum Requirements</h3><ul>{"".join(f"<li>{r}</li>" for r in reqs)}</ul>
</div></body></html>"""


def site(today):
    d = lambda n: today - dt.timedelta(days=n)
    jobs = [
        {"ref": "JHB000410", "title": "Outbound Sales Agent x5", "posted": d(2), "closes": d(-30)},
        {"ref": "JHB000411", "title": "Claims Administrator", "posted": d(5), "closes": d(-25), "salary": ""},
        {"ref": "JHB000390", "title": "Branch Manager", "posted": d(40), "closes": d(-5)},
        {"ref": "JHB000412", "title": "Underwriter", "posted": d(1), "closes": d(-20)},
    ]
    pages = {j["ref"]: vacancy(j["ref"], j["title"], j["posted"], j["closes"],
                               **({"salary": j["salary"]} if "salary" in j else {})) for j in jobs}
    return board(jobs), pages
