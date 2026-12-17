"""Compare the LLM-only baseline with the graph pipeline per research question. No LLM.

- coverage: articles the baseline found relevant (note not "not addressed") vs articles whose question graph has at
  least one item in that question's fields;
- order sensitivity: the numbers stated in the baseline answer when the notes are read in corpus order vs reversed
  order (Jaccard of the two number sets; 1.0 = the same numbers);
- traceability: the graph answer comes with a query, its rows and evidence sentences; the baseline answer has none.

Output: out/eval/baseline_compare.json and .md. Run after eval/baseline_llm_only.py.
"""
import glob, json, os, re, statistics

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NUM = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?%?")


def numbers(text):
    return {n.replace(",", "") for n in NUM.findall(text or "")}


def jaccard(a, b):
    return 1.0 if not a and not b else len(a & b) / len(a | b)


def covered(q, fields):
    n = 0
    for p in glob.glob(os.path.join(ROOT, "out", "rq", q, "stage2", "*.json")):
        r = json.load(open(p, encoding="utf-8"))
        if not r.get("ok"):
            continue
        for f in fields:
            v = r.get(f)
            if isinstance(v, list) and v:
                n += 1
                break
            if isinstance(v, dict) and str(list(v.values())[0]).lower() not in ("", "none", "not_raised", "not_mentioned", "no"):
                n += 1
                break
    return n


def main():
    fields = json.load(open(os.path.join(ROOT, "config", "rq_fields.json")))
    base = json.load(open(os.path.join(ROOT, "out", "baseline", "answers.json"), encoding="utf-8"))
    out = {}
    for q in fields:
        if q not in base:
            continue
        b = base[q]
        fw, rv = numbers(b["forward"]["answer"]), numbers(b["reversed"]["answer"])
        g = json.load(open(os.path.join(ROOT, "out", "rq", q, q + ".json"), encoding="utf-8"))
        out[q] = {"baseline_addressed": b["addressed"], "graph_covered": covered(q, fields[q]),
                  "numbers_forward": sorted(fw), "numbers_reversed": sorted(rv),
                  "order_number_jaccard": round(jaccard(fw, rv), 3),
                  "same_answer_text": b["forward"]["answer"].strip() == b["reversed"]["answer"].strip(),
                  "graph_rows": len(g.get("rows", []))}
    js = list(out.values())
    summ = {"questions": len(js),
            "mean_order_number_jaccard": round(statistics.mean(x["order_number_jaccard"] for x in js), 3),
            "answers_with_identical_numbers": sum(x["order_number_jaccard"] == 1.0 for x in js)}
    json.dump({"summary": summ, "questions": out}, open(os.path.join(ROOT, "out", "eval", "baseline_compare.json"), "w"),
              indent=1)
    md = ["# LLM-only baseline vs graph pipeline", "",
          "Order sensitivity: Jaccard overlap of the numbers stated in the baseline answer when its article notes are "
          "read in corpus order and in reversed order (1.00 = same numbers). Mean %.2f; identical numbers in %d of %d "
          "answers." % (summ["mean_order_number_jaccard"], summ["answers_with_identical_numbers"], summ["questions"]), "",
          "| question | articles relevant (baseline) | articles with items (graph) | numbers, corpus order | "
          "numbers, reversed | overlap |", "|---|---|---|---|---|---|"]
    for q, x in out.items():
        md.append("| %s | %d | %d | %s | %s | %.2f |" % (q, x["baseline_addressed"], x["graph_covered"],
                                                     " ".join(x["numbers_forward"]) or "-",
                                                     " ".join(x["numbers_reversed"]) or "-", x["order_number_jaccard"]))
    open(os.path.join(ROOT, "out", "eval", "baseline_compare.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
