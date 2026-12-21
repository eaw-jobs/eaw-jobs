#!/usr/bin/env python3
"""Wednesday run, part 2: runs only after an EAW approver approved the batch in GitHub.

Moves this week's pending posts into the posting queue and records who approved.
APPROVED_BY is filled by the workflow from GitHub's approval record.
"""
import config, store


def main():
    pending = store.load(config.PENDING, {})
    posts = pending.get("posts", [])
    if not posts:
        print("Nothing pending.")
        return []
    who = config.env("APPROVED_BY", "unknown")
    when = store.now().isoformat(timespec="seconds")
    queue = store.load(config.QUEUE, [])
    ledger = store.load(config.LEDGER, {})
    queued = {q["ref"] for q in queue}
    added = []
    for p in posts:
        if p["ref"] in queued:
            continue
        queue.append({**p, "week": pending["week"], "approved_by": who, "approved_at": when, "attempts": 0})
        ledger[p["ref"]] = {"title": p["title"], "status": "queued", "week": pending["week"],
                            "approved_by": who, "approved_at": when, "posts": {}}
        added.append(p["ref"])
    store.save(config.QUEUE, queue)
    store.save(config.LEDGER, ledger)
    store.save(config.PENDING, {**pending, "posts": [], "approved": {"by": who, "at": when, "refs": added}})
    print(f"Approved by {who}: queued {', '.join(added) or 'nothing new'}. Queue length {len(queue)}.")
    return added


if __name__ == "__main__":
    main()
