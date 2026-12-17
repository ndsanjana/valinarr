"""LLM-only baseline: answer the research questions with the same model, but with no schema, graph, SHACL or SPARQL.

Map-reduce over the same narratives the pipeline uses (prompts in config/baseline_prompts.md):
1. map: for every narrative and question, the model reads the article and writes at most two sentences on what it
   contributes to the question, or "not addressed" (free text, no schema; 567 x 25 calls).
2. batch: the notes that address the question are summarised in batches of at most 120.
3. final: the batch summaries, plus the size of each outlet group, give the answer and its limits.
Steps 2 and 3 run twice, with the notes in corpus order and in reversed order, to see whether the answer depends on
the order the model reads them in.

Output: out/baseline/notes.json, out/baseline/answers.json, out/baseline/ANSWERS_LLM_ONLY.md.

    python eval/baseline_llm_only.py [--questions CS1,SN4] [--workers 16]
"""
import argparse, collections, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from pipeline import extract, llm  # noqa: E402  (no graph libraries needed, so it can run next to the model server)


class run:  # the three loaders this script needs from run.py, without its graph imports
    @staticmethod
    def load_articles(path):
        return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]

    @staticmethod
    def load_records(out, stage):
        d = os.path.join(out, "stage%d" % stage)
        return {f[:-5]: json.load(open(os.path.join(d, f), encoding="utf-8")) for f in os.listdir(d) if f.endswith(".json")}

    @staticmethod
    def questions():
        qs = []
        for line in open(os.path.join(ROOT, "config", "research_questions.md"), encoding="utf-8"):
            m = re.match(r"\s*-\s+([A-Z]{2}\d+)\s+(.*)", line)
            if m:
                qs.append({"id": m.group(1), "question": m.group(2).strip()})
            elif qs and line.startswith("  ") and line.strip() and not line.lstrip().startswith("-"):
                qs[-1]["question"] += " " + line.strip()
        return qs

BATCH = 120
ASCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}, "limits": {"type": "string"}},
           "required": ["answer", "limits"]}


def prompts():
    text = open(os.path.join(ROOT, "config", "baseline_prompts.md"), encoding="utf-8").read()
    parts = re.split(r"^## (\w+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def addressed(note):
    return note and not note.strip().lower().rstrip(".").startswith("not addressed")


def reduce(q, items, sizes, p):
    batches = [items[i:i + BATCH] for i in range(0, len(items), BATCH)]
    summaries = []
    for b in batches:
        lines = "\n".join("[%s | %s | %s | %s] %s" % (a["id"], a["group"], a["lang"], a.get("year", ""), n) for a, n in b)
        r = llm.chat(p["batch"], "Research question %s: %s\n\nNotes (%d articles):\n%s" % (q["id"], q["question"], len(b), lines),
                     max_tokens=900)
        summaries.append(r["content"].strip())
    corpus = "; ".join("%s %s: %d" % (g, l, n) for (g, l), n in sorted(sizes.items()))
    user = ("Research question %s: %s\n\nThe corpus has %d narratives (outlet group and language: %s). %d of them "
            "address the question.\n\n%s" % (q["id"], q["question"], sum(sizes.values()), corpus, len(items),
                                            "\n\n".join("Summary %d:\n%s" % (i + 1, s) for i, s in enumerate(summaries))))
    r = llm.chat(p["final"], user, schema=ASCHEMA, max_tokens=1200)
    out = r["parsed"] or {"answer": "", "limits": "final step did not parse"}
    out["batch_summaries"] = summaries
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions")
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()
    p = prompts()
    arts = {a["id"]: a for a in run.load_articles(os.path.join(ROOT, "data", "articles.jsonl"))}
    r1 = run.load_records(os.path.join(ROOT, "out"), 1)
    nars = [arts[i] for i in sorted(arts) if i in r1 and extract.is_narrative(r1[i])]
    qs = [q for q in run.questions() if not args.questions or q["id"] in args.questions.split(",")]
    sizes = collections.Counter((a["group"], a["lang"]) for a in nars)
    out = os.path.join(ROOT, "out", "baseline")
    os.makedirs(out, exist_ok=True)

    todo = [(a, q) for a in nars for q in qs]  # article by article: the questions share the cached article prefix
    done = [0]

    def one(x):
        a, q = x
        try:
            r = llm.chat(p["map"], extract.user_text(a) + "\n\nResearch question %s: %s" % (q["id"], q["question"]),
                         max_tokens=250)
            return a["id"], q["id"], r["content"].strip(), r["finish"]
        finally:
            done[0] += 1
            if done[0] % 500 == 0:
                print(time.strftime("%H:%M:%S"), "map %d/%d" % (done[0], len(todo)), flush=True)
    notes = {}
    for aid, qid, note, finish in llm.run_many(one, todo, args.workers):
        notes.setdefault(qid, {})[aid] = note if finish == "stop" else ""
    json.dump(notes, open(os.path.join(out, "notes.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    def red(q):
        items = [(arts[i], n) for i, n in sorted(notes[q["id"]].items()) if addressed(n)]
        return q["id"], {"question": q["question"], "addressed": len(items),
                         "forward": reduce(q, items, sizes, p), "reversed": reduce(q, items[::-1], sizes, p)}
    answers = dict(llm.run_many(red, qs, min(args.workers, 8)))
    apath = os.path.join(out, "answers.json")
    allans = json.load(open(apath, encoding="utf-8")) if os.path.exists(apath) else {}
    allans.update(answers)
    json.dump(allans, open(apath, "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    md = ["# Answers from the LLM-only baseline", "",
          "Same model and articles as the pipeline, without schema, graph, SHACL or SPARQL (eval/baseline_llm_only.py). "
          "Each answer was produced twice, with the article notes read in corpus order and in reversed order.", ""]
    for q in run.questions():
        if q["id"] in allans:
            v = allans[q["id"]]
            md += ["## %s %s" % (q["id"], v["question"]), "", "Articles addressing the question: %d" % v["addressed"], "",
                   "**Answer (corpus order):** " + v["forward"]["answer"], "",
                   "**Answer (reversed order):** " + v["reversed"]["answer"], "",
                   "**Limits:** " + v["forward"]["limits"], ""]
    open(os.path.join(out, "ANSWERS_LLM_ONLY.md"), "w", encoding="utf-8").write("\n".join(md))
    print("baseline done:", len(answers), "questions")


if __name__ == "__main__":
    main()
