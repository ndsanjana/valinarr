"""Stage 1 (generic NPF core) and stage 2 (domain extension) extraction, one LLM call per article and stage.

Prompts and JSON schemas live in config/, so a domain expert can change them without touching code:
  config/stage1_prompt.md + config/stage1_schema.json
  config/stage2_prompt.md + config/stage2_schema.json (all domain fields), config/rq_fields.json (which
  fields each research question needs). Stage 2 runs once per research question with only its fields.
In stage2_schema.json the enum value "IDS" stands for the stage 1 character and speaker ids of the
article; it is filled in per article, so stage 2 can only refer to characters and speakers stage 1 found.

Each record keeps the model's raw output ("raw") next to the repaired one, so validation can measure
what the model itself got wrong. Repairs are few and counted: out-of-range sentence ids are dropped,
unknown character ids are blanked, a step's actor is removed from its own targets.
"""
import copy, json, os, re

from . import llm

MAX_SENT = 160  # the longest articles are cut here; recorded per article
CITE = re.compile(r"\s*(\[\d+(?:[-,\s]+\d+)*\][,\s]*)+")


def user_text(a):
    body = "\n".join("[%d] %s" % (i + 1, s) for i, s in enumerate(a["sentences"][:MAX_SENT]))
    return "Title: %s\nOutlet: %s\nDate: %s\n\n%s" % (a["title"], a["outlet"], a["date"], body)


def strip_cites(x):
    """Remove sentence numbers the model wrote inside text fields (they belong in 'sentences' only)."""
    if isinstance(x, str):
        return CITE.sub(" ", x).strip().rstrip(",").strip()
    if isinstance(x, list):
        return [strip_cites(v) for v in x]
    if isinstance(x, dict):
        return {k: (v if k == "sentences" else strip_cites(v)) for k, v in x.items()}
    return x


def ground(x, n):
    """Drop sentence ids outside 1..n everywhere in x; return how many items lost all their evidence."""
    bad = 0
    if isinstance(x, dict):
        if "sentences" in x:
            x["sentences"] = [s for s in x["sentences"] if 1 <= s <= n]
            bad += not x["sentences"]
        for k, v in x.items():
            if k != "sentences":
                bad += ground(v, n)
    elif isinstance(x, list):
        for v in x:
            bad += ground(v, n)
    return bad


def meta(a):
    return {k: a.get(k) for k in ("id", "lang", "outlet", "group", "date", "year", "title")}


def is_narrative(r):
    return bool(r.get("ok") and r["screening"]["has_text"] and r["screening"]["narrative_status"] != "non_narrative")


class Extractor:
    def __init__(self, config_dir, out_dir):
        rd = lambda f: open(os.path.join(config_dir, f), encoding="utf-8").read()
        self.p1, self.s1 = rd("stage1_prompt.md"), json.loads(rd("stage1_schema.json"))
        self.p2 = rd("stage2_prompt.md") if os.path.exists(os.path.join(config_dir, "stage2_prompt.md")) else None
        self.s2 = json.loads(rd("stage2_schema.json")) if self.p2 else None
        self.out = out_dir
        if self.p2:
            # The prompt is a shared header followed by one section per field ("actors: ...", "sectors: ...").
            # A research question's extraction gets the header as its system prompt and only its own fields.
            names = "|".join(self.s2["properties"])
            parts = re.split(r"(?m)^(?=(?:%s):)" % names, self.p2)
            self.p2_header = parts[0].strip()
            self.p2_sections = {p.split(":", 1)[0]: p.strip() for p in parts[1:]}

    # ---------- stage 1 ----------
    def stage1(self, a):
        r = llm.chat(self.p1, user_text(a), schema=self.s1, max_tokens=3500)
        p, n = r["parsed"], min(len(a["sentences"]), MAX_SENT)
        rec = meta(a)
        rec.update(stage=1, finish=r["finish"], tokens_in=r["tokens_in"], tokens_out=r["tokens_out"],
                   n_sentences=n, truncated=len(a["sentences"]) > MAX_SENT, ok=p is not None)
        if p is not None:
            rec["raw"] = copy.deepcopy(p)
            p = strip_cites(p)
            p["characters"] = [c for c in p["characters"] if c["name"].strip()]
            ids = {c["id"] for c in p["characters"]}
            fixes = 0
            for s in p["speakers"]:
                if s["character"] and s["character"] not in ids:
                    s["character"], fixes = "", fixes + 1
            for st in p["plot"]["chain"]:
                if st["actor"] and st["actor"] not in ids:
                    st["actor"], fixes = "", fixes + 1
                keep = [t for t in st["targets"] if t["id"] in ids and t["id"] != st["actor"]]
                fixes += len(st["targets"]) - len(keep)
                st["targets"] = keep
            rec["repairs"] = fixes
            rec["ungrounded"] = ground(p, n)
            rec.update(p)
        self._save(1, rec)
        return rec

    # ---------- stage 2 ----------
    @staticmethod
    def _fill_ids(schema, cids, sids):
        def fill(x):
            if isinstance(x, dict):
                e = x.get("enum")
                if isinstance(e, list) and "IDS" in e:  # "IDS" stands for this article's stage 1 ids
                    vals = cids + sids + [v for v in e if v != "IDS"]
                    return {"enum": vals} if vals else {"type": "string"}
                return {k: fill(v) for k, v in x.items()}
            if isinstance(x, list):
                return [fill(v) for v in x]
            return x
        return fill(schema)

    def stage2_rq(self, a, r1, q, fields):
        """Stage 2 for one research question: only the fields this question needs, with the question stated.
        The system prompt and the article come first and are the same for every question, so the server can
        reuse their cached prefix; the question-specific part comes last."""
        cids = [c["id"] for c in r1["characters"]]
        sids = [s["id"] for s in r1["speakers"]]
        brief = {"characters": [{k: c[k] for k in ("id", "name", "kind", "level", "role")} for c in r1["characters"]],
                 "speakers": [{k: s[k] for k in ("id", "name", "character")} for s in r1["speakers"]],
                 "plot_type": r1["plot"]["plot_type"], "core_claim": r1["core_claim"]}
        user = (user_text(a) + "\n\nStage 1 record:\n" + json.dumps(brief, ensure_ascii=False)
                + "\n\nResearch question %s: %s\nRecord only the fields below, which this question needs.\n\n%s"
                % (q["id"], q["question"], "\n\n".join(self.p2_sections[f] for f in fields)))
        sub = {"type": "object", "properties": {f: self.s2["properties"][f] for f in fields}, "required": list(fields)}
        schema = self._fill_ids(sub, cids, sids)
        r = llm.chat(self.p2_header, user, schema=schema, max_tokens=3000)
        if r["parsed"] is None:  # one retry with a larger budget; what still fails is a repetition loop
            r = llm.chat(self.p2_header, user, schema=schema, max_tokens=6000)
        p, n = r["parsed"], min(len(a["sentences"]), MAX_SENT)
        rec = {"id": a["id"], "question": q["id"], "stage": 2, "finish": r["finish"], "tokens_in": r["tokens_in"],
               "tokens_out": r["tokens_out"], "ok": p is not None}
        if p is not None:
            rec["raw"] = copy.deepcopy(p)
            p = strip_cites(p)
            rec["ungrounded"] = ground(p, n)
            rec.update(p)
        d = os.path.join(self.out, "rq", q["id"], "stage2")
        os.makedirs(d, exist_ok=True)
        json.dump(rec, open(os.path.join(d, a["id"] + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return rec

    def _save(self, stage, rec):
        d = os.path.join(self.out, "stage%d" % stage)
        os.makedirs(d, exist_ok=True)
        json.dump(rec, open(os.path.join(d, rec["id"] + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
