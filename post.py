#!/usr/bin/env python3
"""Daily run: post the next approved item(s) from the queue to every configured network.

Each network is recorded as soon as it succeeds, so a failure on one network is
retried on the next run without double-posting on the others. An item that keeps
failing is dropped after MAX_ATTEMPTS and the run fails, which makes GitHub email
the repo owner.

Unless the LIVE variable is "true" this is a dry run: it prints what it would do
and changes nothing.
"""
import importlib, os, sys, traceback

import config, store

MAX_ATTEMPTS = 3


def captions(ref):
    folder = config.POSTS / ref
    return {p: (folder / f"{p}.txt").read_text() for p in ("facebook", "instagram", "linkedin")
            if (folder / f"{p}.txt").exists()}


def networks():
    out = []
    for name in config.platforms():
        mod = importlib.import_module(f"publishers.{name}")
        ok, why = mod.configured()
        out.append((name, mod, ok, why))
    return out


def main():
    live = config.live()
    queue = store.load(config.QUEUE, [])
    ledger = store.load(config.LEDGER, {})
    nets = networks()
    report, failed = [], False
    print(f"{'LIVE' if live else 'DRY RUN'} · queue has {len(queue)} item(s) · posting up to {config.POSTS_PER_RUN}")
    for name, _, ok, why in nets:
        print(f"  {name:10} {'ready' if ok else 'not set up: ' + why}")

    done_this_run = 0
    i = 0
    seen = set()
    while i < len(queue) and done_this_run < config.POSTS_PER_RUN:
        item = queue[i]
        ref = item["ref"]
        if ref in seen:                                   # a retry moved to the back; leave it for next run
            break
        seen.add(ref)
        rec = ledger.setdefault(ref, {"title": item["title"], "status": "queued", "posts": {}})
        rec.setdefault("posts", {})

        closing = store.closing_date({"closing_date": item.get("closing_date", "")})
        if closing and closing < store.today():
            report.append(f"{ref}: vacancy closed {closing}, dropped without posting")
            if live:
                rec["status"] = "expired"
                queue.pop(i)
            else:
                i += 1
            continue

        item = {**item, "captions": captions(ref)}
        errors = []
        for name, mod, ok, why in nets:
            if name in rec["posts"]:
                continue                                  # already live on this network
            if not ok:
                report.append(f"{ref} {name}: skipped ({why})")
                continue
            if not live:
                report.append(f"{ref} {name}: would post ({len(item['captions'].get(name, ''))} chars)")
                continue
            try:
                res = mod.publish(item)
                rec["posts"][name] = {**res, "at": store.now().isoformat(timespec="seconds")}
                report.append(f"{ref} {name}: posted {res.get('url', '')}")
                store.save(config.LEDGER, ledger)        # keep progress even if a later network fails
            except Exception as e:
                errors.append(f"{name}: {e}")
                report.append(f"{ref} {name}: FAILED {e}")
                traceback.print_exc()

        if not live:
            i += 1
            done_this_run += 1
            continue

        ready = [n for n, _, ok, _ in nets if ok]
        if not errors and all(n in rec["posts"] for n in ready) and ready:
            rec["status"] = "posted"
            rec["posted_at"] = store.now().isoformat(timespec="seconds")
            queue.pop(i)
            done_this_run += 1
        elif not ready:
            report.append("No network is set up yet; leaving the queue untouched.")
            break
        else:
            failed = True
            item_q = queue.pop(i)
            item_q["attempts"] = item_q.get("attempts", 0) + 1
            item_q["last_error"] = "; ".join(errors)
            if item_q["attempts"] >= MAX_ATTEMPTS:
                rec["status"] = "failed"
                rec["error"] = item_q["last_error"]
                report.append(f"{ref}: gave up after {MAX_ATTEMPTS} attempts")
            else:
                queue.append(item_q)                      # retry later, don't block the queue
                rec["status"] = "partly posted" if rec["posts"] else "queued"
            done_this_run += 1

    if live:
        store.save(config.QUEUE, queue)
        store.save(config.LEDGER, ledger)

    md = "\n".join([f"## {'Posted' if live else 'Dry run'}: {store.now():%a %d %b %H:%M}", ""]
                   + [f"- {r}" for r in report or ["Queue is empty."]]
                   + ["", f"{len(queue)} item(s) left in the queue."])
    print(md)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write(md + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
