"""How consistent is a stage 2 field when several research questions extract it separately from the same article?

For every field that more than one question asks for, and every article, compare the values extracted under each
pair of questions: exact agreement for single-valued fields (priority, public), mean Jaccard overlap of the label
sets for list fields (problems, formulations, actors as (id, type), measures as (kind, status), ...).
A second score leaves out the pairs in which neither extraction found anything.
No LLM. Output: out/eval/field_consistency.json.

    python eval/field_consistency.py
"""
import glob, itertools, json, os, statistics

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def labels(field, v):
    """The comparable content of one extracted field value."""
    if v is None:
        return None
    if field in ("priority", "public"):
        return v.get("position") or v.get("mention")
    key = {"actors": lambda x: (x["id"], x["actor_type"]), "problems": lambda x: x["problem"],
           "formulations": lambda x: x["formulation"], "measures": lambda x: (x["kind"], x["status"]),
           "causal_claims": lambda x: x["effect_area"], "trade": lambda x: x["kind"]}.get(field, lambda x: x)
    return frozenset(key(x) for x in v)


def empty(x):
    return not x or x in ("not_raised", "none")


def jaccard(a, b):
    return 1.0 if not a and not b else len(a & b) / len(a | b)


def main():
    fields = json.load(open(os.path.join(ROOT, "config", "rq_fields.json")))
    per_field = {}
    for q, fs in fields.items():
        for f in fs:
            per_field.setdefault(f, []).append(q)
    recs = {}
    for q in fields:
        for p in glob.glob(os.path.join(ROOT, "out", "rq", q, "stage2", "*.json")):
            r = json.load(open(p, encoding="utf-8"))
            if r.get("ok"):
                recs[(q, r["id"])] = r
    ids = sorted({a for _, a in recs})
    out = {}
    for f, qs in sorted(per_field.items()):
        if len(qs) < 2:
            continue
        scores, filled = [], []
        for a in ids:
            vals = [labels(f, recs[(q, a)].get(f)) for q in qs if (q, a) in recs]
            for x, y in itertools.combinations(vals, 2):
                scores.append(float(x == y) if f in ("priority", "public") else jaccard(x, y))
                if not (empty(x) and empty(y)):
                    filled.append(scores[-1])
        out[f] = {"questions": qs, "pairs": len(scores),
                  "measure": "exact agreement" if f in ("priority", "public") else "mean Jaccard of label sets",
                  "score": round(statistics.mean(scores), 3),
                  "score_non_empty": round(statistics.mean(filled), 3),
                  "share_identical": round(sum(s == 1.0 for s in scores) / len(scores), 3)}
    os.makedirs(os.path.join(ROOT, "out", "eval"), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, "out", "eval", "field_consistency.json"), "w"), indent=1)
    for f, v in out.items():
        print("%-14s %2d questions  %-26s %.3f  non-empty %.3f  identical %.3f" % (
            f, len(v["questions"]), v["measure"], v["score"], v["score_non_empty"], v["share_identical"]))


if __name__ == "__main__":
    main()
