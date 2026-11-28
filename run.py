import csv
import difflib
import json
import os
import sys
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import snippets

KEY = os.environ.get("GROQ_API_KEY", "")
MODEL = "openai/gpt-oss-20b"
URL = "https://api.groq.com/openai/v1/chat/completions"
WAIT_SECONDS = 2.5
MAX_TOKENS = 400
OUT = os.path.join(ROOT, "results", "hint_eval", "hints.csv")
FIELDS = ["problem_idx", "problem", "line_idx", "correct_line", "why", "wrong_line",
          "distractors", "level", "sample", "hint", "fallback", "prompt_tokens",
          "completion_tokens", "latency_ms", "prompt_chars"]

STYLE = {
    "weak": ("Give a very subtle nudge. Do NOT reveal the line or its exact "
             "structure — ask a guiding question or point at the *concept* only."),
    "medium": ("Give a moderately direct hint. You may describe what the "
               "correct line should *do*, without writing the exact code."),
    "strong": ("Be direct: reveal the correct line of code, with one short "
               "sentence on why it's correct."),
}

def build_prompt(level, correct_line, why, wrong_line, wrong_reason, problem_name):
    p = (f"You are a patient, encouraging coding tutor helping a learner "
         f"with the exercise '{problem_name}'.\n"
         f"The correct next line is: {correct_line!r}\n"
         f"Why it's correct: {why}\n")
    if wrong_line:
        p += f"The learner just tried: {wrong_line!r} ({wrong_reason}).\n"
    p += (f"\nInstruction: {STYLE[level]}\n"
          f"Respond with 1-2 short, warm sentences. No preamble, no markdown.")
    return p

def ask_groq(prompt):
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7, "max_tokens": MAX_TOKENS}
    if MODEL.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = "low"
    for attempt in range(6):
        t0 = time.perf_counter()
        try:
            r = requests.post(URL, json=body, timeout=60,
                              headers={"Authorization": f"Bearer {KEY}"})
        except requests.RequestException as e:
            err = f"network error: {e}"
            time.sleep(5)
            continue
        ms = round((time.perf_counter() - t0) * 1000, 1)
        if r.status_code == 429:
            wait = float(r.headers.get("retry-after", 10))
            print(f"    rate limit reached, waiting {wait:.0f}s ...")
            time.sleep(wait + 1)
            err = "HTTP 429 rate limit"
            continue
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        data = r.json()
        text = (data["choices"][0]["message"].get("content") or "").strip()
        if not text:
            err = "empty answer (model used all tokens thinking)"
            body["max_tokens"] = min(body["max_tokens"] * 2, 2000)
            continue
        return text, data.get("usage", {}), ms
    raise RuntimeError(f"gave up after retries: {err}")

def jobs():
    for pi, p in enumerate(snippets.PROBLEMS):
        tgt = p["target"]
        wrong_at = {}
        for d in p["distractors"]:
            j = max(range(len(tgt)),
                    key=lambda k: difflib.SequenceMatcher(None, d.strip(), tgt[k].strip()).ratio())
            wrong_at.setdefault(j, []).append(d)
        for li, line in enumerate(tgt):
            why = p["correct_notes"].get(li, "")
            for wl in [None] + wrong_at.get(li, []):
                for lvl in ["weak", "medium", "strong"]:
                    yield pi, p, li, line, why, wl, p["explanations"].get(wl, "") if wl else None, lvl

def main():
    print(f"Key found: {bool(KEY)} | Model: {MODEL}")
    if not KEY:
        sys.exit("No GROQ_API_KEY in this window. Run:  set GROQ_API_KEY=gsk_...")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)

    done = set()
    if os.path.exists(OUT):
        with open(OUT, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("fallback") == "0":
                    done.add((r["problem_idx"], r["line_idx"], r["wrong_line"], r["level"]))
        rows_keep = [r for r in csv.DictReader(open(OUT, newline="", encoding="utf-8"))
                     if r.get("fallback") == "0"]
    else:
        rows_keep = []
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows_keep)
    if done:
        print(f"Keeping {len(done)} real hints from an earlier run.")

    all_jobs = list(jobs())
    failures_in_a_row = 0
    for n, (pi, p, li, line, why, wl, wr, lvl) in enumerate(all_jobs, 1):
        if (str(pi), str(li), wl or "", lvl) in done:
            continue
        prompt = build_prompt(lvl, line, why, wl, wr, p["name"])
        try:
            text, usage, ms = ask_groq(prompt)
            failures_in_a_row = 0
        except RuntimeError as e:
            failures_in_a_row += 1
            print(f"  [{n}/{len(all_jobs)}] FAILED: {e}")
            if failures_in_a_row >= 3:
                sys.exit("\nStopped: Groq failed 3 times in a row. Fix the error above, then run "
                         "this script again — it will continue where it stopped.")
            continue
        with open(OUT, "a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=FIELDS).writerow({
                "problem_idx": pi, "problem": p["name"], "line_idx": li, "correct_line": line,
                "why": why, "wrong_line": wl or "", "distractors": json.dumps(p["distractors"]),
                "level": lvl, "sample": 0, "hint": text, "fallback": 0,
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "latency_ms": ms, "prompt_chars": len(prompt)})
        print(f"  [{n}/{len(all_jobs)}] {p['name']} line {li + 1} {lvl}: {text[:70]}")
        time.sleep(WAIT_SECONDS)

    print(f"\nFinished. Hints saved to {OUT}")
    print("Next: python adaptcode_ext/hint_eval.py auto")

if __name__ == "__main__":
    main()
