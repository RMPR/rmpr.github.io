# /wih: remote jobs open to EMEA

Builds the hidden pages `/wih/` (latest month) and `/wihYYYYMM/` from the
Hacker News "Who is hiring?" thread. It keeps remote jobs that someone living
in Europe, the Middle East or Africa can take.

| File | What it does |
|---|---|
| `classify.py` | Rule-based classifier for one post. No network, no dependencies. |
| `wih.py` | Finds the thread through the HN Algolia API, classifies every top-level post and writes `wih/wihYYYYMM.html` and `wih/index.html`. |
| `test_classify.py` | One short made-up post per rule. |
| `acceptance.py` + `labels.tsv` | Compares the classifier with hand labels on whole threads. |
| `.github/workflows/wih.yml` | Runs daily on the 1st to the 10th of each month, and commits the page when it changes. |

Labels, from most to least open:

- On the page: `WORLDWIDE` (anywhere), `EMEA` (a region list that covers Europe/EMEA/Africa) and `TZ` (time-zone limit only).
- Folded away: `COUNTRY_EMEA` (specific countries, such as "Remote (UK)") and `UNSPECIFIED` (remote, but the post never says where).
- Dropped: `NO`.

To change what's on the page, change `ACCEPTED` in `classify.py` and `SECTIONS` in `wih.py`.

```bash
python3 tools/wih/wih.py --stdout                 # print this month's list
python3 tools/wih/wih.py --month 2026-11 --no-latest   # (re)build an old month without touching /wih
python3 -m unittest discover -s tools/wih -p "test_*.py"
python3 tools/wih/acceptance.py --set heldout --show FN
```
