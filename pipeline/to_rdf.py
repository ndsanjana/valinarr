"""JSON records -> RDF (Turtle) with the small npf: vocabulary described in config/vocabulary.md.

Plain code, no LLM: the model only fills a fixed JSON schema, so any SHACL violation points to an
extraction error, never to a conversion error.

Stage 2 fields are converted generically: a list of objects becomes nodes of a class named after the
field (claims -> npf:Claim, linked by npf:hasClaim), an object becomes one node, a scalar becomes a
literal on the narrative. Values that are stage 1 ids (C1, S2, ...) become links to those nodes, and
"sentences" become npf:evidenceSentence. A new stage 2 field therefore needs no new code.
"""
import re

from rdflib import Graph, Literal, Namespace, RDF
from rdflib.namespace import XSD

NPF = Namespace("https://example.org/npf#")
SKIP = {"id", "stage", "finish", "tokens_in", "tokens_out", "ok", "raw", "ungrounded", "repairs", "lang", "outlet",
        "group", "date", "year", "title", "n_sentences", "truncated"}


def camel(s, upper=False):
    parts = re.split(r"[_\s]+", s)
    out = parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])
    return out[:1].upper() + out[1:] if upper else out


def singular(s):
    return s[:-3] + "y" if s.endswith("ies") else s[:-1] if s.endswith("s") and not s.endswith("ss") else s


def new_graph():
    g = Graph()
    g.bind("npf", NPF)
    return g


def add_article(g, a, n_sentences):
    art = NPF[a["id"]]
    g.add((art, RDF.type, NPF.Article))
    g.add((art, NPF.articleId, Literal(a["id"])))
    g.add((art, NPF.sentenceCount, Literal(n_sentences, datatype=XSD.integer)))
    for k, p in (("lang", "language"), ("outlet", "outlet"), ("group", "outletGroup"), ("title", "title")):
        if a.get(k):
            g.add((art, NPF[p], Literal(a[k])))
    if a.get("date"):
        g.add((art, NPF.date, Literal(a["date"], datatype=XSD.date)))
    if a.get("year"):
        g.add((art, NPF.year, Literal(int(a["year"]), datatype=XSD.integer)))
    return art


def evidence(g, node, item):
    for s in item.get("sentences", []):
        g.add((node, NPF.evidenceSentence, Literal(int(s), datatype=XSD.integer)))


def add_stage1(g, a, p, coded_by="model", tag="N"):
    """p is a stage 1 record (repaired or raw). Returns the narrative node and the id -> node map."""
    aid = a["id"]
    art = add_article(g, a, a.get("n_sentences") or min(len(a.get("sentences", [])), 160))
    nar = NPF["%s_%s" % (aid, tag)]
    g.add((nar, RDF.type, NPF.Narrative))
    g.add((nar, NPF.article, art))
    g.add((nar, NPF.codedBy, Literal(coded_by)))
    sc = p.get("screening", {})
    if sc:
        g.add((nar, NPF.hasText, Literal(bool(sc["has_text"]))))
        g.add((nar, NPF.narrativeStatus, Literal(sc["narrative_status"])))
        g.add((nar, NPF.textType, Literal(sc["text_type"])))
    g.add((nar, NPF.coreClaim, Literal(p.get("core_claim", ""))))
    st = p.get("setting")
    if st:
        sn = NPF["%s_%s_setting" % (aid, tag)]
        g.add((sn, RDF.type, NPF.Setting))
        g.add((nar, NPF.hasSetting, sn))
        for k in ("place", "time", "background"):
            if st.get(k):
                g.add((sn, NPF[k], Literal(st[k])))
    ids = {}
    for c in p.get("characters", []):
        cn = NPF["%s_%s_%s" % (aid, tag, c["id"])]
        ids[c["id"]] = cn
        g.add((cn, RDF.type, NPF.Character))
        g.add((nar, NPF.hasCharacter, cn))
        for k in ("name", "kind", "level", "home", "role", "reason", "portrayal"):
            if c.get(k):
                g.add((cn, NPF[k], Literal(c[k])))
        if "is_narrator" in c:
            g.add((cn, NPF.isNarrator, Literal(bool(c["is_narrator"]))))
        evidence(g, cn, c)
    for s in p.get("speakers", []):
        sn = NPF["%s_%s_%s" % (aid, tag, s["id"])]
        ids[s["id"]] = sn
        g.add((sn, RDF.type, NPF.Speaker))
        g.add((nar, NPF.hasSpeaker, sn))
        for k in ("name", "kind", "level", "stance"):
            if s.get(k):
                g.add((sn, NPF[k], Literal(s[k])))
        if s.get("character"):  # a reference the model made; unknown ids stay untyped so SHACL can flag them
            g.add((sn, NPF.character, NPF["%s_%s_%s" % (aid, tag, s["character"])]))
        evidence(g, sn, s)
    plot = p.get("plot")
    if plot is not None:
        pn = NPF["%s_%s_plot" % (aid, tag)]
        g.add((pn, RDF.type, NPF.Plot))
        g.add((nar, NPF.hasPlot, pn))
        g.add((pn, NPF.plotType, Literal(plot.get("plot_type", "none"))))
        for i, step in enumerate(plot.get("chain", []), 1):
            sn = NPF["%s_%s_step%d" % (aid, tag, i)]
            g.add((sn, RDF.type, NPF.PlotStep))
            g.add((pn, NPF.hasStep, sn))
            g.add((sn, NPF.position, Literal(i, datatype=XSD.integer)))
            g.add((sn, NPF.event, Literal(step.get("event", ""))))
            if step.get("status"):
                g.add((sn, NPF.status, Literal(step["status"])))
            if step.get("actor"):
                g.add((sn, NPF.actor, NPF["%s_%s_%s" % (aid, tag, step["actor"])]))
            for j, t in enumerate(step.get("targets", []), 1):
                im = NPF["%s_%s_step%d_impact%d" % (aid, tag, i, j)]
                g.add((im, RDF.type, NPF.Impact))
                g.add((sn, NPF.hasImpact, im))
                g.add((im, NPF.target, NPF["%s_%s_%s" % (aid, tag, t["id"])]))
                g.add((im, NPF.effect, Literal(t["effect"])))
            evidence(g, sn, step)
    if "moral" in p:
        g.add((nar, NPF.moralText, Literal(p["moral"])))
    if "moral_type" in p:
        g.add((nar, NPF.moralType, Literal(p["moral_type"])))
    return nar, ids


def _value(g, aid, tag, v, ids):
    if isinstance(v, bool):
        return Literal(v)
    if isinstance(v, int):
        return Literal(v, datatype=XSD.integer)
    if isinstance(v, str) and re.fullmatch(r"[CS]\d+", v):
        return ids.get(v, NPF["%s_%s_%s" % (aid, tag, v)])
    return Literal(str(v))


def _fields(g, aid, tag, node, obj, ids):
    for k, v in obj.items():
        if k in ("sentences", "grounded"):
            continue
        for x in (v if isinstance(v, list) else [v]):
            if isinstance(x, (dict, list)) or x in ("", None):
                continue
            g.add((node, NPF[camel(k)], _value(g, aid, tag, x, ids)))
    evidence(g, node, obj)


def add_stage2(g, aid, p, nar, ids, tag="N"):
    for key, val in p.items():
        if key in SKIP:
            continue
        if isinstance(val, list) and val and isinstance(val[0], dict):
            cls = camel(singular(key), upper=True)
            for i, item in enumerate(val, 1):
                node = NPF["%s_%s_%s%d" % (aid, tag, camel(singular(key)), i)]
                g.add((node, RDF.type, NPF[cls]))
                g.add((nar, NPF["has" + cls], node))
                _fields(g, aid, tag, node, item, ids)
        elif isinstance(val, dict):
            cls = camel(key, upper=True)
            node = NPF["%s_%s_%s" % (aid, tag, camel(key))]
            g.add((node, RDF.type, NPF[cls]))
            g.add((nar, NPF["has" + cls], node))
            _fields(g, aid, tag, node, val, ids)
        elif isinstance(val, list):
            for x in val:
                g.add((nar, NPF[camel(key)], _value(g, aid, tag, x, ids)))
        elif val not in ("", None):
            g.add((nar, NPF[camel(key)], _value(g, aid, tag, val, ids)))
