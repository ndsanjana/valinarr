"""Confidence of each stage 2 item, from agreement across the per-question extractions. No LLM.

A field that several research questions need is extracted once per question from the same article (actors up to
14 times). The confidence of an item is the share of those extractions that contain the same item: for list fields
the same label (actors: same id and actor type; problems: same problem; measures: same kind and status; ...), for
single-valued fields (priority, public) the same value. An item from a field that only one question uses, or from an
article where only one extraction of the field parsed, gets no confidence.

The kg step writes the value as npf:confidence on the item's node, so a query can keep only items the model
extracts consistently, e.g. FILTER(?conf > 0.5).
"""
import glob, json, os


def label(field, x):
    key = {"actors": lambda x: (x["id"], x["actor_type"]), "problems": lambda x: x["problem"],
           "formulations": lambda x: x["formulation"], "measures": lambda x: (x["kind"], x["status"]),
           "causal_claims": lambda x: x["effect_area"], "trade": lambda x: x["kind"],
           "sectors": lambda x: x, "priority": lambda x: x.get("position"), "public": lambda x: x.get("mention")}
    return key.get(field, lambda x: json.dumps(x, sort_keys=True))(x)


def labels(field, v):
    if v is None:
        return None
    if isinstance(v, dict):
        return {label(field, v)}
    return {label(field, x) for x in v}


def load(out, fields):
    recs = {}
    for q in fields:
        for p in glob.glob(os.path.join(out, "rq", q, "stage2", "*.json")):
            r = json.load(open(p, encoding="utf-8"))
            if r.get("ok"):
                recs[(q, r["id"])] = r
    return recs


def item_confidence(out, fields):
    """Returns {(question, article, node_local_name): confidence} for every item that has an estimate."""
    from pipeline.to_rdf import camel, singular
    users = {}
    for q, fs in fields.items():
        for f in fs:
            users.setdefault(f, []).append(q)
    recs = load(out, fields)
    conf = {}
    for (q, aid), r in recs.items():
        for f in fields[q]:
            v = r.get(f)
            if v is None or len(users[f]) < 2:
                continue
            runs = [labels(f, recs[(q2, aid)].get(f)) for q2 in users[f] if (q2, aid) in recs]
            runs = [x for x in runs if x is not None]
            if len(runs) < 2:
                continue
            if isinstance(v, dict):
                c = sum(label(f, v) in x for x in runs) / len(runs)
                conf[(q, aid, "%s_N_%s" % (aid, camel(f)))] = round(c, 3)
            elif isinstance(v, list) and v and isinstance(v[0], dict):
                for i, item in enumerate(v, 1):
                    c = sum(label(f, item) in x for x in runs) / len(runs)
                    conf[(q, aid, "%s_N_%s%d" % (aid, camel(singular(f)), i))] = round(c, 3)
    return conf
