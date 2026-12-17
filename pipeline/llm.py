"""Client for an OpenAI-compatible LLM server (we used vLLM serving Gemma 4 31B). Standard library only.

Set LLM_URL (default http://127.0.0.1:8000/v1/chat/completions) and LLM_MODEL (default gemma4-31b).
Every call is cached on disk by its exact input, so re-running an unchanged step costs nothing and the
cache doubles as a record of what the model returned.
"""
import concurrent.futures as cf, hashlib, json, os, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
URL = os.environ.get("LLM_URL", "http://127.0.0.1:8000/v1/chat/completions")
MODEL = os.environ.get("LLM_MODEL", "gemma4-31b")
CACHE = os.environ.get("LLM_CACHE", os.path.join(os.path.dirname(HERE), "cache"))


def chat(system, user, schema=None, temperature=0.0, max_tokens=4000, timeout=900):
    """One call at temperature 0 with thinking off. Returns {"content", "parsed", "finish", "tokens_in", "tokens_out"}."""
    body = {"model": MODEL, "temperature": temperature, "max_tokens": max_tokens, "seed": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "chat_template_kwargs": {"enable_thinking": False}}
    if schema:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "out", "schema": schema}}
    key = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    path = os.path.join(CACHE, key + ".json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    last = None
    for attempt in range(5):
        try:
            req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
            r = json.load(urllib.request.urlopen(req, timeout=timeout))
            break
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
            time.sleep(10 * (attempt + 1))
    else:
        raise RuntimeError("LLM server unreachable at %s: %s" % (URL, last))
    choice = r["choices"][0]
    usage = r.get("usage", {})
    out = {"content": choice["message"].get("content") or "", "parsed": None, "finish": choice.get("finish_reason"),
           "tokens_in": usage.get("prompt_tokens"), "tokens_out": usage.get("completion_tokens")}
    if schema:
        try:
            out["parsed"] = json.loads(out["content"])
        except ValueError:
            pass
    if out["finish"] == "stop" and (out["parsed"] is not None or not schema):
        os.makedirs(CACHE, exist_ok=True)
        json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    return out


def run_many(fn, items, workers=16):
    with cf.ThreadPoolExecutor(workers) as ex:
        return list(ex.map(fn, items))
