"""Decision-model client for Jev by TypeSafe (AGENT-BRIEF.md section 5.2).

Standard library only. Reads keys from .env, never prints them.

Main entry points:
    route()                      -> dict with name, url, model (no key)
    load_intents()               -> {label: description} from data/intents.md
    ask_jev(state, instructions, options, model=None) -> one result dict
    ask_jev_many(items, workers=8)                     -> list of result dicts
    cost_usd(input_tokens)       -> USD at $0.042 per 1M input tokens

Fatal errors stop a whole run and are raised as exceptions:
    AuthError      401, bad key
    CreditError    out of credit (insufficient_quota, credit_balance_exhausted, 402...)
    RequestError   400/422 or another non-retryable 4xx; message shows `detail`
    ServiceError   still failing after 4 retries (429, 529, 5xx, network)
A refusal is NOT fatal: it comes back as a failed row with confidence 0.
"""

import concurrent.futures
import json
import os
import re
import ssl
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(HERE, ".env")
INTENTS_PATH = os.path.join(HERE, "data", "intents.md")

PRICE_PER_M_INPUT = 0.042  # USD per 1M input tokens, output is free
RETRY_WAITS = [1, 2, 4, 8]  # seconds, used when no retry-after header
TIMEOUT_S = 60

ROUTES = [  # order = preference
    {"name": "typesafe", "env": "TYPESAFE_API_KEY",
     "url": "https://api.typesafe.ai/v1/systemone", "model": "jev-1.14.0"},
    {"name": "openrouter", "env": "OPENROUTER_API_KEY",
     "url": "https://openrouter.ai/api/alpha/decisions", "model": "typesafe/jev-1.14"},
    {"name": "aimlapi", "env": "AIMLAPI_API_KEY",
     "url": "https://api.aimlapi.com/v1/decisions", "model": "typesafe/jev-1.14"},
]

CREDIT_MARKERS = ("insufficient_quota", "credit_balance_exhausted",
                  "insufficient credit", "insufficient_credit", "insufficient funds")


class JevError(Exception):
    pass


class AuthError(JevError):
    pass


class CreditError(JevError):
    pass


class RequestError(JevError):
    pass


class ServiceError(JevError):
    pass


# ---------------------------------------------------------------- config

def _read_env():
    env = {}
    if not os.path.exists(ENV_PATH):
        return env
    with open(ENV_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


_ENV = None


def _env():
    global _ENV
    if _ENV is None:
        _ENV = _read_env()
    return _ENV


def route():
    """The route to use: TypeSafe if its key is set, else the first fallback present.
    Returns name, url, model and the env var name, never the key itself."""
    env = _env()
    for r in ROUTES:
        if env.get(r["env"]):
            return dict(r)
    raise AuthError("No Jev key found in .env. Put it after TYPESAFE_API_KEY= (see SETUP-KEYS.md).")


def _key(r):
    return _env()[r["env"]]


def _scrub(text, r):
    """Remove the key from any text before it is shown or raised."""
    k = _env().get(r["env"])
    return text.replace(k, "<key hidden>") if k else text


def load_intents(path=INTENTS_PATH):
    """{label: description} from the table in data/intents.md, in file order."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"\|\s*`([^`]+)`\s*\|\s*(.+?)\s*\|\s*$", line)
            if m:
                out[m.group(1)] = m.group(2)
    return out


def cost_usd(input_tokens):
    return input_tokens * PRICE_PER_M_INPUT / 1e6


# ---------------------------------------------------------------- one call

def _ssl_context():
    """Verified TLS. python.org builds on macOS often ship without CA certificates;
    fall back to the system bundle then. Verification is never turned off."""
    ctx = ssl.create_default_context()
    if not ctx.get_ca_certs() and not os.environ.get("SSL_CERT_FILE"):
        for path in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
            if os.path.exists(path):
                ctx.load_verify_locations(cafile=path)
                break
    return ctx


_SSL = _ssl_context()


def _post(r, body):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(r["url"], data=data, method="POST", headers={
        "Authorization": "Bearer " + _key(r),
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req, timeout=TIMEOUT_S, context=_SSL) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _detail(raw):
    try:
        j = json.loads(raw)
        if isinstance(j, dict):
            return j.get("detail") or j.get("error") or j
        return j
    except Exception:
        return raw[:500]


def _is_credit_problem(status, raw):
    low = raw.lower()
    return status == 402 or any(m in low for m in CREDIT_MARKERS)


def _post_with_retries(r, body, stop=None):
    last = None
    for attempt in range(len(RETRY_WAITS) + 1):
        if stop is not None and stop.is_set():
            raise ServiceError("run stopped after a fatal error on another row")
        try:
            return _post(r, body)
        except urllib.error.HTTPError as e:
            raw = _scrub(e.read().decode("utf-8", "replace"), r)
            s = e.code
            if 400 <= s < 500 and _is_credit_problem(s, raw):
                raise CreditError(f"HTTP {s}: out of credit. Top up your Jev balance. Detail: {_detail(raw)}")
            if s == 401:
                raise AuthError(f"HTTP 401: the key was rejected. Detail: {_detail(raw)}")
            retryable = s in (429, 529) or s >= 500
            if not retryable:
                raise RequestError(f"HTTP {s}: the request is wrong. Detail: {_detail(raw)}")
            last = f"HTTP {s}: {_detail(raw)}"
            wait = None
            ra = e.headers.get("retry-after") if e.headers else None
            if ra:
                try:
                    wait = float(ra)
                except ValueError:
                    wait = None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = _scrub(f"network error: {e}", r)
            wait = None
        if attempt == len(RETRY_WAITS):
            break
        time.sleep(wait if wait is not None else RETRY_WAITS[attempt])
    raise ServiceError(f"still failing after {len(RETRY_WAITS)} retries. Last error: {last}")


def ask_jev(state, instructions, options, model=None, question="intent", stop=None):
    """One request = one message. Returns a dict:
    choice, confidence, probabilities, input_tokens, output_tokens, cost_usd,
    failed (bool), error (str or None), route, model.
    Raises a JevError subclass on fatal errors (see module docstring)."""
    r = route()
    body = {
        "model": model or r["model"],
        "state": state,
        "questions": {question: {"type": "choice", "instructions": instructions,
                                 "criteria": dict(options)}},
    }
    resp = _post_with_retries(r, body, stop)

    usage = resp.get("usage") or {}
    tin = int(usage.get("input_tokens") or 0)
    tout = int(usage.get("output_tokens") or 0)
    reported = usage.get("cost")  # OpenRouter reports USD; prefer it when present
    cost = float(reported) if reported is not None else cost_usd(tin)

    out = {"route": r["name"], "model": resp.get("model", body["model"]),
           "input_tokens": tin, "output_tokens": tout, "cost_usd": cost,
           "cost_reported_by_provider": reported is not None,
           "choice": None, "confidence": 0.0, "probabilities": {},
           "failed": True, "error": None}

    ans = (resp.get("answers") or {}).get(question)
    if not ans:
        out["error"] = "no answer in response"
    elif ans.get("type") == "refusal":
        out["error"] = "refusal"
    else:
        out["choice"] = ans.get("choice")
        out["confidence"] = float(ans.get("confidence") or 0.0)
        out["probabilities"] = ans.get("probabilities") or {}
        if out["choice"] in options:
            out["failed"] = False
        else:
            out["error"] = f"choice not among options: {out['choice']!r}"
            out["confidence"] = 0.0
    return out


# ---------------------------------------------------------------- many calls

def ask_jev_many(items, workers=8, model=None, progress=True):
    """items: list of dicts with id, state, instructions, options.
    Runs `workers` requests in parallel. Returns results in input order,
    each with its `id`. A fatal error (bad key, no credit, bad request,
    retries exhausted) stops the whole run and is re-raised after the
    in-flight requests finish; results gathered so far are attached to
    the exception as `.partial`."""
    stop = threading.Event()
    results = [None] * len(items)
    fatal = []
    done = [0]
    lock = threading.Lock()

    def work(i, it):
        if stop.is_set():
            return
        try:
            res = ask_jev(it["state"], it["instructions"], it["options"], model=model, stop=stop)
        except JevError as e:
            with lock:
                if not fatal:
                    fatal.append(e)
            stop.set()
            return
        res["id"] = it["id"]
        results[i] = res
        with lock:
            done[0] += 1
            if progress and (done[0] % 25 == 0 or done[0] == len(items)):
                print(f"  {done[0]}/{len(items)} done", flush=True)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(lambda p: work(*p), enumerate(items)))

    if fatal:
        e = fatal[0]
        e.partial = [x for x in results if x is not None]
        raise e
    return results


def totals(results):
    tin = sum(r["input_tokens"] for r in results)
    tout = sum(r["output_tokens"] for r in results)
    cost = sum(r["cost_usd"] for r in results)
    n = len(results)
    return {"n": n, "tokens_in": tin, "tokens_out": tout, "cost_usd": cost,
            "cost_per_1000": cost / n * 1000 if n else 0.0,
            "failed": sum(1 for r in results if r["failed"])}


# ---------------------------------------------------------------- smoke test

if __name__ == "__main__":
    import sys
    msg = sys.argv[1] if len(sys.argv) > 1 else "I was charged twice for the same coffee"
    r = route()
    print(f"route: {r['name']}  model: {r['model']}  (key read from .env, not shown)")
    intents = load_intents()
    try:
        res = ask_jev("Message from a customer to a bank's support chat:\n" + msg,
                      "What does the customer want help with?", intents)
    except JevError as e:
        print(f"FAILED ({type(e).__name__}): {e}")
        sys.exit(1)
    top = sorted(res["probabilities"].items(), key=lambda kv: -kv[1])[:3]
    print(json.dumps({
        "message": msg, "choice": res["choice"], "confidence": res["confidence"],
        "top3": top, "input_tokens": res["input_tokens"], "output_tokens": res["output_tokens"],
        "cost_usd": res["cost_usd"], "failed": res["failed"], "error": res["error"],
    }, indent=2))
