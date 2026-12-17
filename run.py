"""Run the whole pipeline with one command:

    python run.py                       # all steps on data/articles.jsonl
    python run.py --limit 20            # a quick try on the first 20 articles
    python run.py --steps kg,shacl      # only some steps (they reuse earlier outputs)

Steps, in order:
  stage1  generic NPF extraction (one LLM call per article)       -> out/stage1/<id>.json
  stage2  per research question: the fields that question needs (config/rq_fields.json), one LLM call
          per article and question                                 -> out/rq/<qid>/stage2/<id>.json
  kg      JSON -> RDF (code only): the generic graph, the raw model output, and one graph per question
          (generic + its own fields)                              -> out/kg/{model,raw}.ttl, out/rq/<qid>/kg.ttl
  shacl   SHACL validation with config/shapes.ttl                  -> out/shacl/report.json, findings.csv
  patterns for the comparative questions in config/patterns.json: WL graph kernel over the narrative
          graphs, outlet-group test and clusters (code only); clusters written to the graph as npf:inCluster
                                                                   -> out/rq/<qid>/patterns.json
  sparql  per question: the LLM writes a SPARQL query from that question's vocabulary, the query runs on
          that question's graph, the LLM summarises the rows      -> out/rq/<qid>/<qid>.{rq,csv,json}, out/ANSWERS.md

The LLM server is any OpenAI-compatible endpoint: set LLM_URL and LLM_MODEL (see README.md).
"""
import argparse, csv, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pipeline import extract, llm, sparql, to_rdf, validate  # noqa: E402

CONFIG = os.path.join(HERE, "config")
STEPS = ["stage1", "stage2", "kg", "shacl", "patterns", "sparql"]


def load_articles(path, limit=None, ids=None):
    arts = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    if ids:
        keep = set(ids)
        arts = [a for a in arts if a["id"] in keep]
    return arts[:limit] if limit else arts


def load_records(out, stage):
    d = os.path.join(out, "stage%d" % stage)
    if not os.path.isdir(d):
        return {}
    return {f[:-5]: json.load(open(os.path.join(d, f), encoding="utf-8")) for f in os.listdir(d) if f.endswith(".json")}


def questions():
    qs = []
    for line in open(os.path.join(CONFIG, "research_questions.md"), encoding="utf-8"):
        m = re.match(r"\s*-\s+([A-Z]{2}\d+)\s+(.*)", line)
        if m:
            qs.append({"id": m.group(1), "question": m.group(2).strip()})
        elif qs and line.startswith("  ") and line.strip() and not line.lstrip().startswith("-"):
            qs[-1]["question"] += " " + line.strip()  # wrapped continuation line
    return qs


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def step_stage1(ex, arts, workers):
    done = [0]

    def one(a):
        try:
            return ex.stage1(a)
        finally:
            done[0] += 1
            if done[0] % 25 == 0:
                log("stage1 %d/%d" % (done[0], len(arts)))
    recs = llm.run_many(one, arts, workers)
    summ = {"articles": len(recs), "parsed": sum(r["ok"] for r in recs),
            "narratives": sum(extract.is_narrative(r) for r in recs),
            "characters": sum(len(r.get("characters", [])) for r in recs),
            "speakers": sum(len(r.get("speakers", [])) for r in recs),
            "repairs": sum(r.get("repairs", 0) for r in recs)}
    log("stage1 done %s" % summ)
    return summ


def rq_fields():
    return json.load(open(os.path.join(CONFIG, "rq_fields.json"), encoding="utf-8"))


def step_stage2(ex, arts, workers, only=None):
    """One extraction per research question with only that question's fields. Calls are ordered article by
    article, so the questions of one article run together and share the server's cached article prefix."""
    if not ex.p2:
        log("stage2 skipped: no config/stage2_prompt.md")
        return None
    r1 = load_records(ex.out, 1)
    fields = rq_fields()
    qs = [q for q in questions() if q["id"] in fields and (not only or q["id"] in only)]
    todo = [(a, r1[a["id"]], q) for a in arts if a["id"] in r1 and extract.is_narrative(r1[a["id"]]) for q in qs]
    done = [0]

    def one(x):
        try:
            return ex.stage2_rq(x[0], x[1], x[2], fields[x[2]["id"]])
        finally:
            done[0] += 1
            if done[0] % 250 == 0:
                log("stage2 %d/%d" % (done[0], len(todo)))
    recs = llm.run_many(one, todo, workers)
    summ = {"questions": len(qs), "calls": len(todo), "parsed": sum(r["ok"] for r in recs),
            "failed": sorted({"%s/%s" % (r["question"], r["id"]) for r in recs if not r["ok"]})}
    log("stage2 done %d calls, %d parsed" % (summ["calls"], summ["parsed"]))
    return summ


def step_kg(out, arts, only=None):
    r1 = load_records(out, 1)
    by_id = {a["id"]: a for a in arts}
    kg = os.path.join(out, "kg")
    os.makedirs(kg, exist_ok=True)

    def generic():
        g = to_rdf.new_graph()
        nodes = {}
        for aid, r in r1.items():
            if aid in by_id and r.get("ok"):
                nodes[aid] = to_rdf.add_stage1(g, dict(by_id[aid], n_sentences=r["n_sentences"]), r)
        return g, nodes
    model, _ = generic()
    raw = to_rdf.new_graph()
    for aid, r in r1.items():
        if aid in by_id and r.get("ok"):
            to_rdf.add_stage1(raw, dict(by_id[aid], n_sentences=r["n_sentences"]), r["raw"])
    model.serialize(os.path.join(kg, "model.ttl"), format="turtle")
    raw.serialize(os.path.join(kg, "raw.ttl"), format="turtle")
    summ = {"model_triples": len(model), "raw_triples": len(raw), "questions": {}}
    from rdflib import Literal
    from rdflib.namespace import XSD
    from pipeline import confidence
    conf = confidence.item_confidence(out, rq_fields())  # agreement across the per-question extractions
    for qid in rq_fields():
        if only and qid not in only:
            continue
        d = os.path.join(out, "rq", qid, "stage2")
        if not os.path.isdir(d):
            continue
        g, nodes = generic()
        for f in os.listdir(d):
            r2 = json.load(open(os.path.join(d, f), encoding="utf-8"))
            if r2.get("ok") and r2["id"] in nodes:
                nar, ids = nodes[r2["id"]]
                to_rdf.add_stage2(g, r2["id"], r2, nar, ids)
        for (q, _, local), c in conf.items():
            if q == qid:
                g.add((to_rdf.NPF[local], to_rdf.NPF.confidence, Literal(c, datatype=XSD.decimal)))
        g.serialize(os.path.join(out, "rq", qid, "kg.ttl"), format="turtle")
        summ["questions"][qid] = len(g)
    log("kg done: generic %d triples, %d question graphs" % (len(model), len(summ["questions"])))
    return summ


def step_shacl(out):
    from rdflib import Graph
    res = {}
    rows_all = []
    for name in ("raw", "model"):
        p = os.path.join(out, "kg", name + ".ttl")
        if not os.path.exists(p):
            continue
        g = Graph().parse(p, format="turtle")
        n = len(set(g.subjects(predicate=to_rdf.NPF.articleId)))
        _, rows = validate.validate(g, os.path.join(CONFIG, "shapes.ttl"))
        res[name] = validate.summary(rows, n)
        rows_all += [dict(r, graph=name) for r in rows]
        log("shacl %s: %d findings in %d articles" % (name, len(rows), n))
    d = os.path.join(out, "shacl")
    os.makedirs(d, exist_ok=True)
    json.dump(res, open(os.path.join(d, "report.json"), "w"), indent=1)
    with open(os.path.join(d, "findings.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["graph", "rule", "severity", "article", "focus", "message"])
        w.writeheader()
        w.writerows(rows_all)
    return res


def step_patterns(out, only=None):
    from pipeline import patterns
    cfg = json.load(open(os.path.join(CONFIG, "patterns.json"), encoding="utf-8"))
    schema = json.load(open(os.path.join(CONFIG, "stage2_schema.json"), encoding="utf-8"))["properties"]
    fields = rq_fields()
    summ = {}
    for qid, opts in cfg.items():
        d = os.path.join(out, "rq", qid)
        if (only and qid not in only) or not os.path.exists(os.path.join(d, "kg.ttl")):
            continue
        own = {sparql.camel(sparql.singular(f) if schema[f].get("type") == "array" else f, upper=True)
               for f in fields[qid]}
        res, g = patterns.run(os.path.join(d, "kg.ttl"), own, language=opts.get("language"))
        g.serialize(os.path.join(d, "kg.ttl"), format="turtle")
        json.dump(res, open(os.path.join(d, "patterns.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        summ[qid] = {"k": res["k"], "outlet_group_vs_rest": res["outlet_group_vs_rest"]}
        log("patterns %s: %d narratives, k=%d, %s" % (qid, res["narratives"], res["k"],
                                                      {k: v["p"] for k, v in res["outlet_group_vs_rest"].items()}))
    return summ


def step_sparql(out, only=None):
    """Per question: the vocabulary shows only the generic graph plus that question's own fields, and the
    query runs on that question's graph."""
    from rdflib import Graph
    base = open(os.path.join(CONFIG, "vocabulary.md"), encoding="utf-8").read()
    schema = json.load(open(os.path.join(CONFIG, "stage2_schema.json"), encoding="utf-8"))
    fields = rq_fields()
    qprompt = open(os.path.join(CONFIG, "sparql_prompt.md"), encoding="utf-8").read()
    aprompt = open(os.path.join(CONFIG, "answer_prompt.md"), encoding="utf-8").read()
    results = []
    for q in questions():
        if (only and q["id"] not in only) or q["id"] not in fields:
            continue
        d = os.path.join(out, "rq", q["id"])
        if not os.path.exists(os.path.join(d, "kg.ttl")):
            continue
        g = Graph().parse(os.path.join(d, "kg.ttl"), format="turtle")
        sub = {"properties": {f: schema["properties"][f] for f in fields[q["id"]]}}
        vocab = base + ("\n\nDomain fields extracted for this question, all linked from npf:Narrative:\n"
                        + sparql.stage2_vocabulary(sub))
        pfile = os.path.join(d, "patterns.json")
        if os.path.exists(pfile):
            vocab += ("\n- npf:inCluster (on npf:Narrative): the narrative's cluster (\"c0\", \"c1\", ...) from a "
                      "graph kernel over this question's narrative graphs; group by it to compare clusters.")
        res = sparql.ask(q, vocab, qprompt, g)
        if os.path.exists(pfile):
            from pipeline import patterns
            res["context"] = patterns.text(json.load(open(pfile, encoding="utf-8")))
        res.update(sparql.answer(res, aprompt))
        res["fields"] = fields[q["id"]]
        sparql.save(res, d)
        results.append(res)
        log("sparql %s: %d rows%s" % (q["id"], len(res.get("rows", [])), " ERROR" if res["error"] else ""))
    summ = {"questions": len(results), "ran": sum(r["error"] is None for r in results),
            "non_empty": sum(bool(r.get("rows")) for r in results)}
    with open(os.path.join(out, "ANSWERS.md"), "w", encoding="utf-8") as f:
        for r in results:
            f.write("## %s %s\n\nFields extracted for this question: %s\n\n```sparql\n%s\n```\n\nRows: %d%s\n\n%s\n\n"
                    "Limits: %s\n\n" % (r["id"], r["question"], ", ".join(r["fields"]), r["query"].strip(),
                                        len(r.get("rows", [])), " (error: %s)" % r["error"] if r["error"] else "",
                                        r.get("answer", ""), r.get("limits", "")))
    log("sparql done %s" % summ)
    return summ


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=os.path.join(HERE, "data", "articles.jsonl"))
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--steps", default=",".join(STEPS))
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ids", help="comma-separated article ids")
    ap.add_argument("--questions", help="comma-separated research question ids (stage2, kg, sparql)")
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()
    steps = [s.strip() for s in args.steps.split(",") if s.strip()]
    qonly = args.questions.split(",") if args.questions else None
    arts = load_articles(args.data, args.limit, args.ids.split(",") if args.ids else None)
    ex = extract.Extractor(CONFIG, args.out)
    log("%d articles, steps %s, LLM %s" % (len(arts), steps, llm.URL))
    spath = os.path.join(args.out, "run_summary.json")
    summary = json.load(open(spath)) if os.path.exists(spath) else {}  # steps not run keep their last summary
    if "stage1" in steps:
        summary["stage1"] = step_stage1(ex, arts, args.workers)
    if "stage2" in steps:
        summary["stage2"] = step_stage2(ex, arts, args.workers, qonly)
    if "kg" in steps:
        summary["kg"] = step_kg(args.out, arts, qonly)
    if "shacl" in steps:
        summary["shacl"] = step_shacl(args.out)
    if "patterns" in steps:
        summary["patterns"] = step_patterns(args.out, qonly)
    if "sparql" in steps:
        summary["sparql"] = step_sparql(args.out, qonly)
    os.makedirs(args.out, exist_ok=True)
    json.dump(summary, open(spath, "w"), indent=1)
    log("done")


if __name__ == "__main__":
    main()
