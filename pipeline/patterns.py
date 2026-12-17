"""Graph-kernel comparison of narratives for the comparative research questions (config/patterns.json).

For one question's graph (out/rq/<qid>/kg.ttl):
1. View: per narrative, the narrative node, the nodes one link away (setting, plot, characters, speakers)
   and this question's own stage 2 nodes plus what they link to. Plot steps and the article metadata are
   left out. A node's label is its class plus its closed-vocabulary values (properties with at most
   MAX_VALUES distinct values in the graph, so names, events and other free text drop out).
2. Kernel: Weisfeiler-Lehman subtree features (Shervashidze et al. 2011), WL_ITER iterations, cosine.
3. Two-sample test: is each outlet group's set of narratives different from the rest (MMD^2, labels permuted
   within language, so a language difference alone cannot produce a result)?
4. Clusters: spectral clustering on the kernel, k chosen by silhouette, stability = mean AMI over seeds;
   each cluster profiled by its outlet groups and its most over-represented node labels.
The cluster of each narrative is written back into the graph as npf:inCluster, so SPARQL can group by it.
"""
import collections, itertools, json, os
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")  # silences a joblib core-count warning on Windows
import numpy as np
from rdflib import Literal, URIRef
from rdflib.namespace import RDF
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_mutual_info_score as AMI, silhouette_score

from . import to_rdf

NPF = to_rdf.NPF
MAX_VALUES = 25
WL_ITER = 2
SKIP = {"article", "codedBy", "question", "inCluster", "narrativeStatus"}  # metadata or bookkeeping


def local(u):
    return str(u).split("#")[-1]


def categorical(g):
    vals = collections.defaultdict(set)
    for s, p, o in g:
        if isinstance(o, Literal) and o.datatype is None and local(p) not in SKIP:
            vals[local(p)].add(str(o))
    return {p for p, v in vals.items() if len(v) <= MAX_VALUES}


def narrative_graph(g, nar, cats, own):
    """own: class names of this question's stage 2 nodes. Entity nodes are labelled by their class; each of
    their closed-vocabulary values is a leaf node ("role=Hero") linked to them, so WL sees single values at
    iteration 0 and their combinations from iteration 1."""
    nodes, edges = {}, []

    def links(n):
        return [(local(p), o) for p, o in g.predicate_objects(n)
                if isinstance(o, URIRef) and p != RDF.type and local(p) not in SKIP]

    def add(n):
        if n in nodes:
            return
        nodes[n] = next((local(o) for o in g.objects(n, RDF.type)), "Node")
        for p, o in g.predicate_objects(n):
            if isinstance(o, Literal) and local(p) in cats:
                leaf = (n, local(p), str(o))
                nodes[leaf] = "%s.%s=%s" % (nodes[n], local(p), o)
                edges.append((n, "has", leaf))
    add(nar)
    frontier = []
    for p, o in links(nar):
        add(o); edges.append((nar, p, o)); frontier.append(o)
    for n in frontier:  # second hop only out of this question's own nodes (e.g. Problem -> raisedBy -> Character)
        if nodes[n] in own:
            for p, o in links(n):
                add(o); edges.append((n, p, o))
    return nodes, edges


def wl_features(nodes, edges):
    nb = collections.defaultdict(list)
    for a, e, b in edges:
        nb[a].append((e, b)); nb[b].append(("~" + e, a))
    cur = dict(nodes)
    feats = collections.Counter(cur.values())
    for it in range(WL_ITER):
        cur = {n: cur[n] + "{" + ",".join(sorted(e + ">" + cur[m] for e, m in nb[n])) + "}" for n in cur}
        feats.update("wl%d:%s" % (it + 1, v) for v in cur.values())
    return feats


def kernel(feats):
    vocab = {f: i for i, f in enumerate(sorted({f for c in feats for f in c}))}
    X = np.zeros((len(feats), len(vocab)))
    for r, c in enumerate(feats):
        for f, v in c.items():
            X[r, vocab[f]] = v
    X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-12
    return X @ X.T


def mmd2(K, a, b):
    return K[np.ix_(a, a)].mean() + K[np.ix_(b, b)].mean() - 2 * K[np.ix_(a, b)].mean()


def mmd_test(K, groups, strata, n=999, seed=0, min_n=8):
    r = np.random.default_rng(seed)
    g, s = np.array(groups), np.array(strata)
    out = {}
    for grp in sorted(set(groups)):
        a, b = np.where(g == grp)[0], np.where(g != grp)[0]
        if len(a) < min_n or len(b) < min_n:
            continue
        obs, hits = mmd2(K, a, b), 0
        for _ in range(n):
            p = g.copy()
            for st in set(strata):
                idx = np.where(s == st)[0]
                p[idx] = r.permutation(p[idx])
            hits += mmd2(K, np.where(p == grp)[0], np.where(p != grp)[0]) >= obs
        out[grp] = {"n": int(len(a)), "mmd2": round(float(obs), 4), "p": round((hits + 1) / (n + 1), 4)}
    return out


def spectral(K, k, seed):
    return SpectralClustering(k, affinity="precomputed", random_state=seed, assign_labels="kmeans").fit_predict(np.clip(K, 0, None))


def perm_ami(lab, grp, n=999, seed=0):
    r = np.random.default_rng(seed)
    obs = AMI(grp, lab)
    hits = sum(AMI(r.permutation(np.array(grp)), lab) >= obs for _ in range(n))
    return {"ami": round(float(obs), 3), "p": round((hits + 1) / (n + 1), 4)}


def run(kg_path, own, language=None, k_range=(2, 8), seeds=5):
    """own: class names of the question's stage 2 nodes. Returns (summary, graph with npf:inCluster)."""
    from rdflib import Graph
    g = Graph().parse(kg_path, format="turtle")
    cats = categorical(g)
    rows = []
    for nar in g.subjects(RDF.type, NPF.Narrative):
        art = g.value(nar, NPF.article)
        if (str(g.value(nar, NPF.codedBy)) != "model" or art is None
                or str(g.value(nar, NPF.narrativeStatus)) == "non_narrative"):
            continue
        lang, grp = str(g.value(art, NPF.language)), str(g.value(art, NPF.outletGroup))
        if language and lang != language:
            continue
        nodes, edges = narrative_graph(g, nar, cats, own)
        rows.append({"nar": nar, "id": str(g.value(art, NPF.articleId)), "lang": lang, "group": grp,
                     "labels": collections.Counter(nodes.values()), "feats": wl_features(nodes, edges)})
    rows.sort(key=lambda r: r["id"])
    K = kernel([r["feats"] for r in rows])
    groups, langs = [r["group"] for r in rows], [r["lang"] for r in rows]
    D = np.sqrt(np.clip(2 - 2 * K, 0, None))
    np.fill_diagonal(D, 0)
    sil = {k: round(float(silhouette_score(D, spectral(K, k, 0), metric="precomputed")), 4)
           for k in range(k_range[0], k_range[1] + 1)}
    k = max(sil, key=sil.get)
    runs = [spectral(K, k, s) for s in range(seeds)]
    lab = runs[0]
    overall = collections.Counter(l for r in rows for l in set(r["labels"]))
    clusters = []
    for c in sorted(set(lab), key=lambda c: -(lab == c).sum()):
        mem = [rows[j] for j in np.where(lab == c)[0]]
        inside = collections.Counter(l for r in mem for l in set(r["labels"]))
        lift = sorted((inside[l] / len(mem) - overall[l] / len(rows), l) for l in inside if inside[l] >= 5)
        clusters.append({"cluster": "c%d" % c, "n": len(mem),
                         "outlet_groups": dict(collections.Counter(r["group"] for r in mem).most_common()),
                         "languages": dict(collections.Counter(r["lang"] for r in mem).most_common()),
                         "typical_labels": [{"label": l, "share": round(inside[l] / len(mem), 2),
                                             "share_overall": round(overall[l] / len(rows), 2)}
                                            for x, l in reversed(lift[-6:])],
                         "examples": [r["id"] for r in mem[:5]]})
    for r, l in zip(rows, lab):
        g.add((r["nar"], NPF.inCluster, Literal("c%d" % l)))
    summary = {"narratives": len(rows), "language": language or "both", "node_label_properties": sorted(cats),
               "outlet_group_vs_rest": mmd_test(K, groups, langs),
               "k": k, "silhouette_by_k": sil, "stability_ami": round(float(np.mean(
                   [AMI(a, b) for a, b in itertools.combinations(runs, 2)])), 3),
               "clusters_vs_outlet_group": perm_ami(lab, groups), "clusters": clusters}
    return summary, g


def text(summary):
    """Short plain-text version for the answer step."""
    lines = ["Graph-kernel comparison (WL subtree kernel over %d narrative graphs, language %s):"
             % (summary["narratives"], summary["language"]),
             "Outlet group vs the rest, MMD two-sample test permuted within language (p < 0.05 = the group's "
             "narratives differ in structure and labels):"]
    for grp, v in summary["outlet_group_vs_rest"].items():
        lines.append("- %s: n=%d, MMD2=%.4f, p=%.3f" % (grp, v["n"], v["mmd2"], v["p"]))
    sil = summary["silhouette_by_k"]  # keys are strings once the summary went through JSON
    lines.append("Clusters: k=%d, silhouette %.3f, stability AMI %.3f, agreement with outlet group AMI %.3f (p=%.3f)."
                 % (summary["k"], sil.get(summary["k"], sil.get(str(summary["k"]))), summary["stability_ami"],
                    summary["clusters_vs_outlet_group"]["ami"], summary["clusters_vs_outlet_group"]["p"]))
    for c in summary["clusters"]:
        lines.append("- %s (n=%d) outlet groups %s; typical labels: %s" % (
            c["cluster"], c["n"], json.dumps(c["outlet_groups"]),
            "; ".join("%s (%d%% vs %d%%)" % (t["label"], 100 * t["share"], 100 * t["share_overall"])
                      for t in c["typical_labels"][:4])))
    return "\n".join(lines)
