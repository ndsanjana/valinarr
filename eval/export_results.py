"""Collect the shareable results of a run from out/ in results/. No LLM.

results/ANSWERS.md                  per question: fields, LLM judgement of the query, query, answer and limits
results/tables/<qid>.csv            full result table of the query
results/baseline_answers.md         the answers of the LLM-only baseline
results/evaluation/*.json           the numbers of the evaluation

Article texts, extraction records and graphs stay in out/.

    python eval/export_results.py
"""
import json, os, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT, RES = os.path.join(ROOT, "out"), os.path.join(ROOT, "results")
EVALUATION = ["run_summary.json", "shacl/report.json", "eval/human_agreement.json", "eval/field_consistency.json",
              "eval/confidence.json", "eval/graph_checks.json", "eval/baseline_compare.json"]
VERDICT = {"sound": "addresses the question", "partly": "addresses the question in part", "wrong": "incorrect",
           "not answerable": "needs data outside the corpus"}


def load(*p):
    return json.load(open(os.path.join(*p), encoding="utf-8"))


def block(r, qid):
    query = "\n".join(l for l in r["query"].splitlines() if l.strip() and not l.startswith("PREFIX"))
    return ["```sparql", query, "```", "", "Result: %d rows ([table](tables/%s.csv))" % (len(r["rows"]), qid), "",
            "**Answer:** " + r["answer"], "", "**Limits:** " + r["limits"], ""]


def main():
    for d in ("tables", "evaluation"):
        os.makedirs(os.path.join(RES, d), exist_ok=True)
    judgement = load(HERE, "query_judgement.json")["verdicts"]
    md = ["# Research questions and answers", "",
          "For every question, the model wrote a SPARQL query, the query ran on that question's graph, and the model "
          "summarised up to 60 rows of the result. An LLM judged how well each query addresses its question. The "
          "answers are model output: read them together with the query, the limits and the judgement.", "",
          "The PREFIX lines are left out. All queries use `PREFIX npf: <https://example.org/npf#>`.", ""]
    for qid, fields in load(ROOT, "config", "rq_fields.json").items():
        d = os.path.join(OUT, "rq", qid)
        r, v = load(d, qid + ".json"), judgement[qid]
        md += ["## %s %s" % (qid, r["question"]), "", "Fields: %s" % ", ".join(fields), "",
               "**LLM judgement of the query:** %s. %s" % (VERDICT[v["verdict"]], v["note"][0].upper() + v["note"][1:] + "."), ""] + block(r, qid)
        shutil.copy(os.path.join(d, qid + ".csv"), os.path.join(RES, "tables", qid + ".csv"))
        if os.path.exists(os.path.join(d, "patterns.json")):
            shutil.copy(os.path.join(d, "patterns.json"), os.path.join(RES, "evaluation", "narrative_comparison_%s.json" % qid))
    open(os.path.join(RES, "ANSWERS.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md))
    shutil.copy(os.path.join(OUT, "baseline", "ANSWERS_LLM_ONLY.md"), os.path.join(RES, "baseline_answers.md"))
    for f in EVALUATION:
        name = "shacl_report.json" if f.startswith("shacl") else os.path.basename(f)
        shutil.copy(os.path.join(OUT, f), os.path.join(RES, "evaluation", name))
    print("results written to", RES)


if __name__ == "__main__":
    main()
