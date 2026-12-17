"""Validate an RDF graph against config/shapes.ttl with pySHACL and summarise the findings per rule."""
import collections, re

import pyshacl
from rdflib import Graph, Namespace, RDF

SH = Namespace("http://www.w3.org/ns/shacl#")


def validate(data_graph, shapes_path):
    shapes = Graph().parse(shapes_path, format="turtle")
    conforms, results, _ = pyshacl.validate(data_graph, shacl_graph=shapes, advanced=True, allow_warnings=True)
    rows = []
    for r in results.subjects(RDF.type, SH.ValidationResult):
        msg = str(results.value(r, SH.resultMessage) or "")
        focus = str(results.value(r, SH.focusNode) or "")
        sev = str(results.value(r, SH.resultSeverity) or "").rsplit("#", 1)[-1]
        rule = (re.match(r"(R\d+)", msg) or re.match(r"()", "")).group(1) or "other"
        art = re.search(r"#([^_#]+)(?:_|$)", focus)  # node IRIs are <article id>_<tag>_<part>
        rows.append({"rule": rule, "severity": sev, "article": art.group(1) if art else "", "focus": focus,
                     "message": msg})
    return conforms, rows


def summary(rows, n_articles):
    by_rule = collections.Counter(r["rule"] for r in rows)
    arts = collections.defaultdict(set)
    for r in rows:
        arts[r["rule"]].add(r["article"])
    return {"articles": n_articles, "findings": len(rows),
            "by_rule": {k: {"findings": by_rule[k], "articles": len(arts[k])} for k in sorted(by_rule, key=lambda x: (len(x), x))},
            "articles_with_any_violation": len({r["article"] for r in rows if r["severity"] == "Violation"})}
