"""Agreement between the stage 1 extraction and human coders on characters, roles, levels and moral type. No LLM.

The model record is compared with every available annotation of the same article, and every pair of coders with
each other (the human reference). Characters are paired one to one by the sentences that support them, because
names differ across transcriptions and translations. The majority baseline gives the most frequent human label to
every comparison that is scored for the model.

The annotations are not part of this repository. The script reads the export of the annotation tool:
  profiles: {user id: {coder: number}}
  articles: {key: {url, text}}
  subs:     {user id: {key: {chars: [{id, name, en, role, level}], anns: [{cat, c, s, e, t}], codes: {...}}}}
where anns are text spans (cat "char" marks character c, "mpol" and "mideo" mark a policy or ideological moral).

    python eval/human_agreement.py --annotations annotations.json

Output: out/eval/human_agreement.json (counts and scores only; coders are numbered C1, C2, ...).
"""
import argparse, collections, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ROLES = {1: "Hero", 2: "Villain", 3: "Victim", 4: "Beneficiary"}  # any other code is left out
LEVELS = {1: "State-level", 2: "Domain-level", 3: "Citizen-level"}  # the coders had no "Abstract force"


def squash(s):
    return re.sub(r"\s+", "", s or "")


def norm_url(u):
    return (u or "").strip().rstrip("/").replace("http://", "https://")


def span_sentences(text, sentences, start, end, span):
    """1-based numbers of the sentences a coder's span falls in. Offsets count only if the span text sits at them;
    otherwise the span text is looked up in the sentences (whitespace ignored)."""
    if span is None or text[start:end] == span:
        hit, cur = set(), 0
        for i, s in enumerate(sentences, 1):
            at = text.find(s, cur)
            if at < 0:
                continue
            cur = at + len(s)
            if at < end and start < cur:
                hit.add(i)
        if hit:
            return hit
    t = squash(span)
    return {i for i, s in enumerate(sentences, 1) if t in squash(s)} if t else set()


def coder_coding(sub, text, sentences):
    """One coder's annotation of one article in the common shape {"chars": [...], "moral": ...}."""
    spans = collections.defaultdict(set)
    for a in sub.get("anns") or []:
        if a.get("cat") == "char" and a.get("c"):
            spans[a["c"]] |= span_sentences(text, sentences, a["s"], a["e"], a.get("t"))
    chars = []
    for c in sub.get("chars") or []:
        if c.get("id") in spans and not spans[c["id"]]:
            continue  # marked only in text the model did not see
        chars.append({"name": (c.get("en") or c.get("name") or "").strip(), "role": ROLES.get(c.get("role")),
                      "level": LEVELS.get(c.get("level")), "sents": spans.get(c.get("id"), set())})
    codes, cats = sub.get("codes") or {}, {a.get("cat") for a in sub.get("anns") or []}
    policy = "mpol" in cats or codes.get("mpol") == 1
    ideology = "mideo" in cats or codes.get("mideo") == 1
    return {"chars": chars, "moral": "Dual" if policy and ideology else "Policy" if policy
            else "Ideological" if ideology else "None"}


def model_coding(rec):
    """A stage 1 record in the same shape. The narrator is never a character."""
    chars = [{"name": (c.get("name") or "").strip(), "role": None if c.get("role") in (None, "", "None") else c["role"],
              "level": c.get("level") or None, "sents": set(c.get("sentences") or [])}
             for c in rec.get("characters") or [] if not c.get("is_narrator")]
    return {"chars": chars, "moral": rec.get("moral_type") or "None"}


def same_name(x, y):
    """Equal names, or the shorter one (two or more words) is a run of whole words in the longer one."""
    a, b = sorted((re.findall(r"[a-z0-9]+", (n or "").lower()) for n in (x, y)), key=len)
    if not a or a == b:
        return bool(a)
    return len(a) >= 2 and any(b[k:k + len(a)] == a for k in range(len(b) - len(a) + 1))


def match_chars(a, b):
    """One-to-one (index in a, index in b) pairs, most shared sentences first. Ties: same name, then same role and
    level, then the closest first sentence. Characters without a sentence are matched by name only."""
    def first(c):
        return min(c["sents"]) if c["sents"] else 0
    cand = []
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            overlap, name = len(x["sents"] & y["sents"]), same_name(x["name"], y["name"])
            if overlap or ((not x["sents"] or not y["sents"]) and name):
                labels = (x["role"] == y["role"]) + (x["level"] == y["level"])
                cand.append((overlap, name, labels, -abs(first(x) - first(y)), -i, -j))
    used_a, used_b, out = set(), set(), []
    for *_, i, j in sorted(cand, reverse=True):
        if -i not in used_a and -j not in used_b:
            used_a.add(-i)
            used_b.add(-j)
            out.append((-i, -j))
    return sorted(out)


def compare(a, b):
    """One comparison: character counts and the label pairs (from a, from b) that can be scored."""
    pairs = match_chars(a["chars"], b["chars"])
    out = {"n_a": len(a["chars"]), "n_b": len(b["chars"]), "matched": len(pairs), "moral": [(a["moral"], b["moral"])]}
    for k, scheme in (("role", ROLES), ("level", LEVELS)):
        labels = [(a["chars"][i][k], b["chars"][j][k]) for i, j in pairs]
        out[k] = [p for p in labels if p[0] in scheme.values() and p[1] in scheme.values()]
    return out


def aggregate(comps):
    """Micro-averaged scores over comparisons. "majority" is the share of b's most frequent label."""
    n_a, n_b, tp = (sum(c[k] for c in comps) for k in ("n_a", "n_b", "matched"))
    p, r = tp / n_a if n_a else 0.0, tp / n_b if n_b else 0.0
    out = {"comparisons": len(comps), "precision": round(p, 3), "recall": round(r, 3),
           "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}
    for k in ("role", "level", "moral"):
        labels = [x for c in comps for x in c[k]]
        top = max(collections.Counter(y for _, y in labels).values(), default=0)
        out[k] = {"pairs": len(labels), "agreement": round(sum(x == y for x, y in labels) / len(labels), 3) if labels else None,
                  "majority": round(top / len(labels), 3) if labels else None}
    return out


def load_coders(export, articles):
    """Article id -> {coder label -> coding}, for the articles of this corpus (matched by URL)."""
    urls = {norm_url(a["url"]): i for i, a in articles.items()}
    users = sorted(export["subs"], key=lambda u: int(export["profiles"][u]["coder"]) if u in export["profiles"] else 999)
    out = {}
    for n, u in enumerate(users, 1):
        for key, sub in export["subs"][u].items():
            art = export["articles"][key]
            aid = urls.get(norm_url(art.get("url"))) or urls.get(norm_url((art.get("meta") or {}).get("Source URL")))
            if aid:
                out.setdefault(aid, {})["C%d" % n] = coder_coding(sub, art.get("text") or "", articles[aid]["sentences"])
    return out


def score(model, coders):
    res = {}
    for lang in sorted({i.split("-")[1] for i in coders}):
        mc, cc, arts = [], [], [i for i in coders if i.split("-")[1] == lang and i in model]
        for aid in arts:
            cs = [coders[aid][c] for c in sorted(coders[aid])]
            mc += [compare(model[aid], c) for c in cs]
            cc += [compare(x, y) for i, x in enumerate(cs) for y in cs[i + 1:]]
        res[lang] = {"articles": len(arts), "model_vs_coder": aggregate(mc), "coder_vs_coder": aggregate(cc)}
        for k in ("role", "level", "moral"):
            del res[lang]["coder_vs_coder"][k]["majority"]  # the baseline belongs to the model comparisons
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--annotations", required=True)
    ap.add_argument("--data", default=os.path.join(ROOT, "data", "articles.jsonl"))
    ap.add_argument("--out", default=os.path.join(ROOT, "out"))
    args = ap.parse_args()
    articles = {a["id"]: a for a in (json.loads(l) for l in open(args.data, encoding="utf-8") if l.strip())}
    coders = load_coders(json.load(open(args.annotations, encoding="utf-8")), articles)
    model = {i: model_coding(json.load(open(os.path.join(args.out, "stage1", i + ".json"), encoding="utf-8"))) for i in coders}
    res = score(model, coders)
    os.makedirs(os.path.join(args.out, "eval"), exist_ok=True)
    json.dump(res, open(os.path.join(args.out, "eval", "human_agreement.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
