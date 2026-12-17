"""What does a majority filter on the confidence scores keep? No LLM.

The filter removes stage 2 items with confidence of 0.5 or less, that is, items that no majority of the repeated
extractions contains. Items without a score are not counted.

1. Per field, over the items of all questions: number of items, mean confidence, share retained by the filter.
2. Per research question: the same over all of its fields.
3. Policy priority per question and label: how many labels there are and how many are retained.

Run after the kg step. Output: out/eval/confidence.json.

    python eval/confidence_eval.py
"""
import collections, json, os, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "out")
sys.path.insert(0, ROOT)
from rdflib import Graph, Namespace  # noqa: E402
from pipeline import confidence  # noqa: E402

NPF = Namespace("https://example.org/npf#")
THRESHOLD = 0.5


def summary(cs):
    return {"items": len(cs), "mean_confidence": round(statistics.mean(cs), 3),
            "retained": round(sum(c > THRESHOLD for c in cs) / len(cs), 3)} if cs else {"items": 0}


def priority_labels(q):
    g = Graph().parse(os.path.join(OUT, "rq", q, "kg.ttl"), format="turtle")
    n, kept = collections.Counter(), collections.Counter()
    for node in g.objects(None, NPF.hasPriority):
        c = g.value(node, NPF.confidence)
        if c is not None:
            label = str(g.value(node, NPF.position))
            n[label] += 1
            kept[label] += float(c) > THRESHOLD
    return {"all": {"labels": sum(n.values()), "retained": sum(kept.values())},
            **{k: {"labels": n[k], "retained": kept[k]} for k in sorted(n)}}


def main():
    fields = json.load(open(os.path.join(ROOT, "config", "rq_fields.json")))
    by_field, by_question = collections.defaultdict(list), {q: [] for q in fields}
    for (q, _, local), c in confidence.item_confidence(OUT, fields).items():
        by_field[local.split("_N_")[1].rstrip("0123456789")].append(c)
        by_question[q].append(c)
    out = {"threshold": THRESHOLD, "fields": {f: summary(cs) for f, cs in sorted(by_field.items())},
           "questions": {q: summary(cs) for q, cs in by_question.items()},
           "priority_labels": {q: priority_labels(q) for q, fs in fields.items() if "priority" in fs}}
    os.makedirs(os.path.join(OUT, "eval"), exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "eval", "confidence.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
