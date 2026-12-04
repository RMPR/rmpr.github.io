#!/usr/bin/env python3
"""Acceptance test: compare classify.py with hand labels on whole threads.

    python3 tools/wih/acceptance.py            # all labelled threads
    python3 tools/wih/acceptance.py --show FN  # list the misses (FP for wrong picks)

labels.tsv holds one hand label per post ("<post id>\t<thread id>\t<label>").
Posts that never mention remote work were not labelled, and count as NO.
Threads are fetched once from the HN Algolia API and cached in
~/.cache/wih (or $WIH_CACHE).
"""

import argparse
import collections
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import classify as C  # noqa: E402

CACHE = os.environ.get("WIH_CACHE", os.path.expanduser("~/.cache/wih"))


def thread(tid):
    path = os.path.join(CACHE, f"{tid}.json")
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        req = urllib.request.Request(f"https://hn.algolia.com/api/v1/items/{tid}",
                                     headers={"User-Agent": "wih-acceptance-test"})
        with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
            f.write(r.read())
        time.sleep(1)
    with open(path) as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default=os.path.join(HERE, "labels.tsv"))
    ap.add_argument("--set", choices=["dev", "heldout", "all"], default="all",
                    help="dev: threads the rules were tuned on; heldout: threads they never saw")
    ap.add_argument("--show", choices=["FP", "FN"])
    args = ap.parse_args()

    gold, threads = {}, collections.defaultdict(set)
    for line in open(args.labels):
        if not line.strip() or line.startswith("#"):
            continue
        pid, tid, label, split = line.split()
        if args.set != "all" and split != args.set:
            continue
        gold[int(pid)] = label
        threads[int(tid)].add(int(pid))

    acc = set(C.ACCEPTED)
    tp = fp = fn = 0
    cm = collections.Counter()
    misses = []
    for tid in sorted(threads):
        for c in thread(tid).get("children", []):
            if not c.get("text"):
                continue
            want = gold.get(c["id"], "NO")
            got, why = C.classify(c["text"])
            cm[(want, got)] += 1
            g, p = want in acc, got in acc
            tp += g and p
            fp += p and not g
            fn += g and not p
            if g != p:
                misses.append(("FN" if g else "FP", c["id"], want, got, why))

    prec, rec = tp / max(1, tp + fp), tp / max(1, tp + fn)
    print(f"{len(threads)} threads, {sum(cm.values())} posts. Accepted = {', '.join(C.ACCEPTED)}")
    print(f"precision {prec:.3f}  recall {rec:.3f}  (TP {tp}, FP {fp}, FN {fn})")
    print("hand \\ program".ljust(15) + "".join(l[:8].rjust(9) for l in C.ORDER))
    for w in C.ORDER:
        print(w.ljust(15) + "".join(str(cm[(w, g)]).rjust(9) for g in C.ORDER))
    if args.show:
        for kind, pid, want, got, why in misses:
            if kind == args.show:
                print(f"{kind} https://news.ycombinator.com/item?id={pid}  hand={want} program={got} ({why})")


if __name__ == "__main__":
    main()
