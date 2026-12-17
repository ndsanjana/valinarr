"""The model writes one SPARQL query per research question, the query runs on the knowledge graph, and the
model writes a short answer from the result rows only.

The model sees the question and the graph vocabulary (config/vocabulary.md, plus the stage 2 part that is
generated from config/stage2_schema.json). If a query fails to parse or run, the error goes back to the
model for another attempt, up to three in total. Everything is saved: the query, its rows, and the answer text.
"""
import csv, json, os, re

from . import llm
from .to_rdf import camel, singular

QSCHEMA = {"type": "object", "properties": {"query": {"type": "string"}, "explanation": {"type": "string"}},
           "required": ["query", "explanation"]}
ASCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}, "limits": {"type": "string"}},
           "required": ["answer", "limits"]}
MAX_ROWS_TO_MODEL = 60


def stage2_vocabulary(schema):
    """Describe the stage 2 classes and properties the converter will produce from the schema."""
    lines = []
    for key, spec in schema.get("properties", {}).items():
        if spec.get("type") == "array" and spec.get("items", {}).get("type") == "object":
            cls = camel(singular(key), upper=True)
            lines.append("- npf:%s, linked from the Narrative by npf:has%s. Properties:" % (cls, cls))
            props = spec["items"]["properties"]
        elif spec.get("type") == "object":
            cls = camel(key, upper=True)
            lines.append("- npf:%s, linked from the Narrative by npf:has%s. Properties:" % (cls, cls))
            props = spec["properties"]
        else:
            lines.append("- on the Narrative: npf:%s %s" % (camel(key), describe(spec)))
            continue
        for k, v in props.items():
            if k == "sentences":
                lines.append("  - npf:evidenceSentence (integer sentence numbers)")
            elif k != "grounded":
                lines.append("  - npf:%s %s" % (camel(k), describe(v)))
    return "\n".join(lines)


def describe(spec):
    if spec.get("type") == "array":
        return "(zero or more values) " + describe(spec.get("items", {}))
    e = spec.get("enum")
    if e and "IDS" in e:
        rest = [x for x in e if x != "IDS"]
        return "-> a npf:Character or npf:Speaker node of the same article" + (
            "" if not rest else ", or the literal " + " or ".join('"%s"' % x for x in rest))
    if e:
        return "one of: " + ", ".join('"%s"' % x for x in e)
    return "(%s)" % spec.get("type", "string")


def unbound_selected(q):
    """Variables in the SELECT clause that are neither used in the body nor computed with AS (rdflib
    accepts such queries and silently returns an empty column)."""
    m = re.search(r"SELECT\s+(DISTINCT\s+)?(.*?)\bWHERE\b", q, re.S | re.I)
    if not m:
        return []
    head, body = m.group(2), q[m.end():q.rfind("}")]  # the WHERE block only, not GROUP/ORDER BY
    computed = set(re.findall(r"\bAS\s+\?(\w+)", head, re.I))
    bare = re.findall(r"\?(\w+)", re.sub(r"\(.*?\bAS\s+\?\w+\s*\)", " ", head, flags=re.S | re.I))
    return [v for v in bare if v not in computed and not re.search(r"\?%s\b" % v, body)]


def run_query(graph, q):
    bad = unbound_selected(q)
    if bad:
        raise ValueError("selected variable(s) %s are never bound; compute a count as "
                         "(COUNT(DISTINCT ?article) AS ?n)" % ", ".join("?" + v for v in bad))
    res = graph.query(q)
    cols = [str(v) for v in res.vars]
    rows = [[("" if x is None else str(x)) for x in row] for row in res]
    return cols, rows


def ask(question, vocab, prompt, graph):
    user = "Graph vocabulary:\n%s\n\nResearch question %s: %s" % (vocab, question["id"], question["question"])
    r = llm.chat(prompt, user, schema=QSCHEMA, max_tokens=2500)
    p = r["parsed"] or {"query": "", "explanation": "no parse"}
    out = {"id": question["id"], "question": question["question"], "query": p["query"],
           "explanation": p["explanation"], "attempts": 1, "error": None}
    for attempt in (1, 2, 3):
        try:
            out["columns"], out["rows"] = run_query(graph, out["query"])
            out["error"] = None
            break
        except Exception as e:  # parse, evaluation or unbound-variable error: retry with the error message
            out["error"] = "%s: %s" % (type(e).__name__, str(e)[:300])
            if attempt == 3:
                out["columns"], out["rows"] = [], []
                break
            r = llm.chat(prompt, user + "\n\nYour previous query:\n%s\n\nIt failed with: %s\nWrite a corrected query."
                         % (out["query"], out["error"]), schema=QSCHEMA, max_tokens=2500)
            p = r["parsed"] or p
            out["query"], out["explanation"], out["attempts"] = p["query"], p["explanation"], attempt + 1
    return out


def answer(res, prompt):
    table = [res.get("columns", [])] + res.get("rows", [])[:MAX_ROWS_TO_MODEL]
    user = ("Research question %s: %s\n\nSPARQL query:\n%s\n\nResult (%d rows%s):\n%s"
            % (res["id"], res["question"], res["query"], len(res.get("rows", [])),
               ", first %d shown" % MAX_ROWS_TO_MODEL if len(res.get("rows", [])) > MAX_ROWS_TO_MODEL else "",
               "\n".join(" | ".join(r) for r in table)))
    if res.get("context"):  # e.g. the graph-kernel comparison for comparative questions
        user += "\n\n" + res["context"]
    r = llm.chat(prompt, user, schema=ASCHEMA, max_tokens=1200)
    return r["parsed"] or {"answer": "", "limits": "answer could not be parsed"}


def save(res, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    open(os.path.join(out_dir, res["id"] + ".rq"), "w", encoding="utf-8").write(res["query"] + "\n")
    with open(os.path.join(out_dir, res["id"] + ".csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(res.get("columns", []))
        w.writerows(res.get("rows", []))
    json.dump(res, open(os.path.join(out_dir, res["id"] + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
