import argparse
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

import _bootstrap
import ext_config
from study_logger import CsvLog, LLM_FIELDS

import config
import hint_policy

_rl = {"last": 0.0}
_rl_lock = threading.Lock()
MIN_INTERVAL_S = 4.6

def _pace():
    with _rl_lock:
        wait = MIN_INTERVAL_S - (time.monotonic() - _rl["last"])
        if wait > 0:
            time.sleep(wait)
        _rl["last"] = time.monotonic()

def _retry_after(error_body, default=3.0):
    m = re.search(r"try again in ([\d.]+)(ms|s)", error_body)
    if not m:
        return default
    v = float(m.group(1))
    return (v / 1000 if m.group(2) == "ms" else v) + 0.5

_log = CsvLog(ext_config.LLM_CALLS_CSV, LLM_FIELDS)

_session = {"id": ""}
_cache = {}
_cache_enabled = {"on": False}

ASSUMED_HINT_PROMPT_TOKENS = 125
ASSUMED_HINT_COMPLETION_TOKENS = 45
ASSUMED_PROBLEM_PROMPT_TOKENS = 520
ASSUMED_PROBLEM_COMPLETION_TOKENS = 650

def set_session(session_id):
    _session["id"] = session_id

def price_for(model):
    return ext_config.PRICING_USD_PER_M.get(model, ext_config.DEFAULT_PRICE)

def cost_usd(model, prompt_tokens, completion_tokens):
    p_in, p_out = price_for(model)
    return (prompt_tokens * p_in + completion_tokens * p_out) / 1_000_000

def _groq_chat_once(messages, temperature, max_tokens, model=None, timeout=30):
    model = model or config.GROQ_MODEL

    info = {
        "model": model,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "latency_ms": 0.0,
        "provider_total_time_s": "",
        "ok": 0,
        "error": "",
    }

    if not config.GROQ_API_KEY:
        info["error"] = "no_api_key"
        print("GROQ ERROR: API key is missing.")
        return None, info

    body_data = {
        "model": model,
        "messages": messages,
    }

    if "gpt-oss" in model.lower():
        body_data["max_completion_tokens"] = max(300, max_tokens)
        body_data["reasoning_effort"] = "low"
        body_data["temperature"] = temperature
    else:
        body_data["max_tokens"] = max_tokens
        body_data["temperature"] = temperature

    body = json.dumps(body_data).encode("utf-8")

    req = urllib.request.Request(
        config.GROQ_API_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {config.GROQ_API_KEY}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0",
        },
    )

    start = time.perf_counter()

    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))

        info["latency_ms"] = round((time.perf_counter() - start) * 1000, 1)

        usage = data.get("usage", {}) or {}

        info["prompt_tokens"] = int(usage.get("prompt_tokens", 0))
        info["completion_tokens"] = int(usage.get("completion_tokens", 0))
        info["total_tokens"] = int(
            usage.get("total_tokens", info["prompt_tokens"] + info["completion_tokens"])
        )
        info["provider_total_time_s"] = usage.get("total_time", "")

        content = data["choices"][0]["message"].get("content", "")

        if not content or not content.strip():
            info["error"] = "empty_response"
            print("GROQ ERROR: Empty response received.")
            return None, info

        info["ok"] = 1
        return content.strip(), info

    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8", errors="replace")

        info["latency_ms"] = round((time.perf_counter() - start) * 1000, 1)
        info["error"] = f"HTTP {e.code}: {error_body[:300]}"

        print("GROQ ERROR:", info["error"])
        return None, info

    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError, OSError) as e:
        info["latency_ms"] = round((time.perf_counter() - start) * 1000, 1)
        info["error"] = type(e).__name__ + ": " + str(e)[:300]

        print("GROQ ERROR:", info["error"])
        return None, info

def groq_chat(messages, temperature, max_tokens, model=None, timeout=30, retries=6):
    for attempt in range(retries + 1):
        _pace()
        text, info = _groq_chat_once(messages, temperature, max_tokens, model, timeout)
        if text is not None or not info["error"].startswith("HTTP 429"):
            return text, info
        time.sleep(_retry_after(info["error"]) * (1 + attempt * 0.5))
    return text, info

def _record(purpose, info, level="", problem_name="", fallback=0, cache_hit=0):
    _log.write(
        session_id=_session["id"],
        purpose=purpose,
        model=info.get("model", ""),
        level=level,
        problem_name=problem_name,
        prompt_tokens=info.get("prompt_tokens", 0),
        completion_tokens=info.get("completion_tokens", 0),
        total_tokens=info.get("total_tokens", 0),
        latency_ms=info.get("latency_ms", 0),
        provider_total_time_s=info.get("provider_total_time_s", ""),
        cost_usd=round(
            cost_usd(info.get("model", ""), info.get("prompt_tokens", 0), info.get("completion_tokens", 0)),
            8,
        ),
        ok=info.get("ok", 0),
        fallback_used=fallback,
        cache_hit=cache_hit,
        error=info.get("error", ""),
    )

def build_hint_prompt(level, correct_line, why_correct, wrong_line=None, wrong_reason=None, problem_name=""):
    prompt = (
        f"You are a patient, encouraging coding tutor helping "
        f"a learner with the exercise '{problem_name}'.\n"
        f"The correct next line is: {correct_line!r}\n"
        f"Why it's correct: {why_correct}\n"
    )

    if wrong_line:
        prompt += f"The learner just tried: {wrong_line!r} ({wrong_reason}).\n"

    prompt += (
        f"\nInstruction: {hint_policy._STYLE_INSTRUCTIONS[level]}\n"
        "Respond with 1-2 short, warm sentences. "
        "No preamble, no markdown."
    )

    return prompt

def generate_hint_with_info(level, correct_line, why_correct, wrong_line=None, wrong_reason=None, problem_name="", model=None, log=True):
    if level == "none":
        return None, {"fallback": 0}

    key = (problem_name, correct_line, level, wrong_line)

    if _cache_enabled["on"] and key in _cache:
        if log:
            _record("hint", {"model": model or config.GROQ_MODEL}, level, problem_name, cache_hit=1)
        return _cache[key], {"fallback": 0, "cache_hit": 1}

    prompt = build_hint_prompt(level, correct_line, why_correct, wrong_line, wrong_reason, problem_name)

    text, info = groq_chat(
        [{"role": "user", "content": prompt}],
        temperature=0.7,
        max_tokens=120,
        model=model,
    )

    fallback = 0

    if text is None:
        text = hint_policy._fallback_hint(level, correct_line, why_correct)
        fallback = 1
    elif _cache_enabled["on"]:
        _cache[key] = text

    if log:
        _record("hint", info, level, problem_name, fallback=fallback)

    info["fallback"] = fallback
    return text, info

def logged_generate_hint_text(level, correct_line, why_correct, wrong_line=None, wrong_reason=None, problem_name=""):
    text, _ = generate_hint_with_info(level, correct_line, why_correct, wrong_line, wrong_reason, problem_name)
    return text

def logged_post_to_groq(payload):
    text, info = groq_chat(
        payload["messages"],
        payload.get("temperature", 0.9),
        payload.get("max_tokens", 1200),
        model=payload.get("model"),
        timeout=30,
    )

    _record("problem_generation", info)

    if text is None:
        raise RuntimeError(info.get("error", "Groq call failed"))

    return text

def install(cache=False):
    import problem_generator

    _cache_enabled["on"] = bool(cache)

    hint_policy.generate_hint_text = logged_generate_hint_text
    problem_generator._post_to_groq = logged_post_to_groq

def _read_calls():
    import pandas as pd

    path = os.path.join(_bootstrap.DATA_DIR, ext_config.LLM_CALLS_CSV)

    if not os.path.exists(path):
        return None

    df = pd.read_csv(path)
    return df if len(df) else None

def summary():
    import pandas as pd

    df = _read_calls()

    if df is None:
        print("No study_data/llm_calls.csv yet — play a session or run hint_eval.py generate.")
        return None

    real = df[(df["ok"] == 1) & (df["cache_hit"] == 0)]

    rows = []

    for purpose, group in df.groupby("purpose"):
        r = real[real["purpose"] == purpose]

        rows.append({
            "purpose": purpose,
            "calls_total": len(group),
            "billed_calls": len(r),
            "fallback_calls": int(group["fallback_used"].sum()),
            "cache_hits": int(group["cache_hit"].sum()),
            "mean_prompt_tokens": round(r["prompt_tokens"].mean(), 1) if len(r) else 0,
            "mean_completion_tokens": round(r["completion_tokens"].mean(), 1) if len(r) else 0,
            "median_latency_ms": round(r["latency_ms"].median(), 1) if len(r) else 0,
            "p95_latency_ms": round(r["latency_ms"].quantile(0.95), 1) if len(r) else 0,
            "usd_per_call": round(r["cost_usd"].mean(), 7) if len(r) else 0,
            "usd_total": round(r["cost_usd"].sum(), 5),
        })

    out = pd.DataFrame(rows)

    path = os.path.join(_bootstrap.RESULTS_DIR, "llm_cost_summary.csv")
    out.to_csv(path, index=False)

    print(out.to_string(index=False))
    print(f"\nSaved -> {path}")

    return out

def measured_or_assumed():
    df = _read_calls()

    model = config.GROQ_MODEL

    hp = ASSUMED_HINT_PROMPT_TOKENS
    hc = ASSUMED_HINT_COMPLETION_TOKENS
    pp = ASSUMED_PROBLEM_PROMPT_TOKENS
    pc = ASSUMED_PROBLEM_COMPLETION_TOKENS

    source = "assumed"

    if df is not None:
        real = df[(df["ok"] == 1) & (df["cache_hit"] == 0)]

        h = real[real["purpose"] == "hint"]
        p = real[real["purpose"] == "problem_generation"]

        if len(h):
            hp = h["prompt_tokens"].mean()
            hc = h["completion_tokens"].mean()
            source = "measured"

        if len(p):
            pp = p["prompt_tokens"].mean()
            pc = p["completion_tokens"].mean()

    return {
        "model": model,
        "hint_prompt": hp,
        "hint_completion": hc,
        "problem_prompt": pp,
        "problem_completion": pc,
        "source": source,
    }

def project(students, sessions, hints_per_session, generated_problems_per_session=0.0, cache_hit_rate=0.0, quiet=False):
    m = measured_or_assumed()

    per_hint = cost_usd(m["model"], m["hint_prompt"], m["hint_completion"])
    per_problem = cost_usd(m["model"], m["problem_prompt"], m["problem_completion"])

    n_hints = students * sessions * hints_per_session * (1 - cache_hit_rate)
    n_problems = students * sessions * generated_problems_per_session

    total = n_hints * per_hint + n_problems * per_problem

    tokens = (
        n_hints * (m["hint_prompt"] + m["hint_completion"])
        + n_problems * (m["problem_prompt"] + m["problem_completion"])
    )

    result = {
        "students": students,
        "sessions": sessions,
        "hints_per_session": hints_per_session,
        "cache_hit_rate": cache_hit_rate,
        "billed_hint_calls": int(n_hints),
        "usd_per_hint": per_hint,
        "total_tokens": int(tokens),
        "total_usd": total,
        "usd_per_student": total / max(students, 1),
        "token_source": m["source"],
        "model": m["model"],
    }

    if not quiet:
        for key, value in result.items():
            print(f"{key:>20}: {value}")

    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("summary")

    p = sub.add_parser("project")
    p.add_argument("--students", type=int, default=100)
    p.add_argument("--sessions", type=int, default=12)
    p.add_argument("--hints-per-session", type=float, default=15)
    p.add_argument("--generated-problems-per-session", type=float, default=0.0)
    p.add_argument("--cache-hit-rate", type=float, default=0.0)

    args = parser.parse_args()

    if args.cmd == "summary":
        summary()
    else:
        project(
            args.students,
            args.sessions,
            args.hints_per_session,
            args.generated_problems_per_session,
            args.cache_hit_rate,
        )
