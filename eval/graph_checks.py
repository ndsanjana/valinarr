"""Checks on the shared core and the question graphs. No LLM. Run after the sparql step.

- shared core: its triples and their share of each question graph
- evidence: characters, speakers and plot steps of the narratives that cite at least one sentence
- counts across questions: articles with a policy or rule under implementation, in every graph with that field
- portrayal and effects: characters named "China" cast as victims, and articles on trade barriers in which a
  mainland central leadership actor is harmed in a plot step
- length of the generated queries, without prefixes, comments and blank lines

Output: out/eval/graph_checks.json.

    python eval/graph_checks.py
"""
import json, os, statistics

from rdflib import Graph

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "out")
NPF = "PREFIX npf: <https://example.org/npf#>\n"
ELEMENTS = NPF + """SELECT (COUNT(DISTINCT ?x) AS ?n) (COUNT(DISTINCT ?y) AS ?cited) WHERE {
  ?nar npf:narrativeStatus ?s ; npf:hasCharacter|npf:hasSpeaker|(npf:hasPlot/npf:hasStep) ?x .
  FILTER(?s != "non_narrative")
  OPTIONAL { ?x npf:evidenceSentence ?e . BIND(?x AS ?y) } }"""
IMPLEMENTING = NPF + """SELECT (COUNT(DISTINCT ?nar) AS ?n) WHERE {
  ?nar npf:hasMeasure ?m . ?m npf:kind "policy_or_rule" ; npf:status "implementing" . }"""
CHINA_VICTIM = NPF + """SELECT (COUNT(DISTINCT ?nar) AS ?n) WHERE {
  ?nar npf:hasCharacter ?c . ?c npf:name "China" ; npf:role "Victim" . }"""
LEADERSHIP_HARMED = NPF + """SELECT (COUNT(DISTINCT ?nar) AS ?n) WHERE {
  ?nar npf:hasTrade/npf:kind "trade_barrier" ; npf:hasActor ?a ; npf:hasPlot/npf:hasStep/npf:hasImpact ?i .
  ?a npf:actorType "central_leadership" ; npf:mainlandChina "yes" ; npf:id ?c .
  ?i npf:target ?c ; npf:effect "harms" . }"""


def load(*p):
    return Graph().parse(os.path.join(OUT, *p), format="turtle")


def ask(g, q):
    return [int(x) for x in next(iter(g.query(q)))]


def lines(q):
    return sum(1 for l in q.splitlines() if l.strip() and not l.strip().startswith(("PREFIX", "#")))


def main():
    fields = json.load(open(os.path.join(os.path.dirname(HERE), "config", "rq_fields.json")))
    core = load("kg", "model.ttl")
    elements, cited = ask(core, ELEMENTS)
    share, unchanged, implementing, length, china = {}, [], {}, {}, {}
    for q, fs in fields.items():
        g = load("rq", q, "kg.ttl")
        share[q] = round(len(core) / len(g), 3)
        unchanged.append(all(t in g for t in core))
        length[q] = lines(open(os.path.join(OUT, "rq", q, q + ".rq"), encoding="utf-8").read())
        if "measures" in fs:
            implementing[q] = ask(g, IMPLEMENTING)[0]
        if {"actors", "trade"} <= set(fs):
            china[q] = {"china_as_victim": ask(g, CHINA_VICTIM)[0], "leadership_harmed": ask(g, LEADERSHIP_HARMED)[0]}
    res = {"core_triples": len(core), "core_in_every_question_graph": all(unchanged),
           "core_share": {"min": min(share.values()), "median": statistics.median(share.values()),
                          "max": max(share.values()), "by_question": share},
           "elements": elements, "elements_citing_a_sentence": cited,
           "articles_with_policy_implementing": implementing, "portrayal_and_effects": china,
           "query_lines": {"min": min(length.values()), "max": max(length.values())}}
    os.makedirs(os.path.join(OUT, "eval"), exist_ok=True)
    json.dump(res, open(os.path.join(OUT, "eval", "graph_checks.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
