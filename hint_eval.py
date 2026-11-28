import argparse
import difflib
import json
import os
import random
import re

import numpy as np
import pandas as pd
from scipy import stats

import _bootstrap
import ext_config
import llm_usage
import snippets
import config

OUT = os.path.join(_bootstrap.RESULTS_DIR, "hint_eval")
os.makedirs(OUT, exist_ok=True)
HINTS_CSV = os.path.join(OUT, "hints.csv")
LEVELS = ["weak", "medium", "strong"]
LEVEL_ORD = {"weak": 1, "medium": 2, "strong": 3}

def cmd_generate(samples, with_wrong=True):
    if not config.GROQ_API_KEY:
        print("WARNING: GROQ_API_KEY not set — hints will be the TEMPLATE fallback, "
              "not LLM output. Set the key to evaluate the real system.")
    llm_usage.set_session("hint_eval")
    rows = []
    for pi, p in enumerate(snippets.PROBLEMS):
        tgt = p["target"]
        wrong_at = {}
        for d in p["distractors"]:
            j = max(range(len(tgt)), key=lambda k: difflib.SequenceMatcher(None, d.strip(), tgt[k].strip()).ratio())
            wrong_at.setdefault(j, []).append(d)
        for li, line in enumerate(tgt):
            why = p["correct_notes"].get(li, "")
            contexts = [(None, None)] + ([(d, p["explanations"].get(d, "")) for d in wrong_at.get(li, [])]
                                         if with_wrong else [])
            for wl, wr in contexts:
                for lvl in LEVELS:
                    for s in range(samples):
                        text, info = llm_usage.generate_hint_with_info(lvl, line, why, wl, wr, p["name"])
                        rows.append({
                            "problem_idx": pi, "problem": p["name"], "line_idx": li,
                            "correct_line": line, "why": why, "wrong_line": wl or "",
                            "distractors": json.dumps(p["distractors"]), "level": lvl,
                            "sample": s, "hint": text, "fallback": info.get("fallback", 0),
                            "prompt_tokens": info.get("prompt_tokens", 0),
                            "completion_tokens": info.get("completion_tokens", 0),
                            "latency_ms": info.get("latency_ms", 0),
                            "prompt_chars": len(llm_usage.build_hint_prompt(lvl, line, why, wl, wr, p["name"]))
                        })
        print(f"  {p['name']}: done")
    df = pd.DataFrame(rows)
    df.to_csv(HINTS_CSV, index=False)
    print(f"{len(df)} hints -> {HINTS_CSV}")
    return df

_TOK = re.compile(r"[A-Za-z_][A-Za-z_0-9]*|\d+|==|!=|<=|>=|//|\*\*|[%+\-*/<>=]")
_TRIVIAL = {"(", ")", ":", ",", "="}

def _norm(s):
    return re.sub(r"[\s`'\"]", "", s or "").lower()

def _code_tokens(line):
    return [t for t in _TOK.findall(line) if t not in _TRIVIAL]

def _syllables(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and n > 1:
        n -= 1
    return max(n, 1)

def flesch(text):
    sents = max(1, len(re.findall(r"[.!?]+", text)))
    words = re.findall(r"[A-Za-z']+", text)
    if not words:
        return np.nan
    syl = sum(_syllables(w) for w in words)
    return 206.835 - 1.015 * len(words) / sents - 84.6 * syl / len(words)

def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)

def auto_metrics(df):
    out = df.copy()
    hint = out["hint"].fillna("")
    out["contains_correct_line"] = [int(_norm(c) in _norm(h)) for c, h in zip(out["correct_line"], hint)]
    out["directness"] = [len(set(_code_tokens(c)) & set(_code_tokens(h))) / max(1, len(set(_code_tokens(c))))
                         for c, h in zip(out["correct_line"], hint)]
    echo = []
    for h, dj, c in zip(hint, out["distractors"], out["correct_line"]):
        ds = json.loads(dj) if isinstance(dj, str) and dj else []
        echo.append(int(any(_norm(d) in _norm(h) and _norm(d) != _norm(c) for d in ds)))
    out["echoes_distractor"] = echo
    out["n_sentences"] = [max(1, len(re.findall(r"[.!?]+(\s|$)", h))) for h in hint]
    out["n_words"] = [len(h.split()) for h in hint]
    out["length_ok"] = (out["n_sentences"] <= 2).astype(int)
    out["flesch"] = [flesch(h) for h in hint]
    out["leak"] = ((out["level"] != "strong") & (out["contains_correct_line"] == 1)).astype(int)
    return out

def cmd_auto():
    df = auto_metrics(pd.read_csv(HINTS_CSV))
    df.to_csv(os.path.join(OUT, "hints_scored.csv"), index=False)
    rows = []
    for lvl in LEVELS:
        g = df[df["level"] == lvl]
        k = int(g["contains_correct_line"].sum())
        lo, hi = wilson(k, len(g))
        rows.append({
            "level": lvl, "n": len(g), "contains_correct_line": k / max(len(g), 1),
            "ci95_low": lo, "ci95_high": hi, "directness_mean": g["directness"].mean(),
            "directness_sd": g["directness"].std(), "echoes_distractor": g["echoes_distractor"].mean(),
            "length_ok": g["length_ok"].mean(), "words_mean": g["n_words"].mean(),
            "flesch_mean": g["flesch"].mean(), "fallback_rate": g["fallback"].mean()
        })
    tab = pd.DataFrame(rows)
    tab.to_csv(os.path.join(OUT, "auto_summary.csv"), index=False)
    import sim_common as sc
    print(sc.md(tab))
    groups = [df[df["level"] == l]["directness"].values for l in LEVELS]
    if all(len(g) > 1 for g in groups):
        H = stats.kruskal(*groups)
        rho = stats.spearmanr(df["level"].map(LEVEL_ORD), df["directness"])
        print(f"\nDirectness rises with level? Kruskal-Wallis H={H.statistic:.2f}, p={H.pvalue:.3g}; "
              f"Spearman rho(level, directness)={rho.correlation:.3f}, p={rho.pvalue:.3g}")
    print("\nInterpretation: 'contains_correct_line' is answer LEAKAGE for weak/medium (want ~0) "
          "and REVEAL ACCURACY for strong (want ~1).")
    if df["fallback"].mean() > 0.5:
        print("NOTE: most hints are template fallbacks (no Groq key) — do not report these numbers.")
    return tab

JUDGE_PROMPT = """You are an expert programming instructor auditing hints written for novice Python learners.
Exercise: {problem}
Correct next line: {correct!r}
Why it is correct: {why}
Intended hint level: {level} — {level_def}
Hint to audit: {hint!r}

Return ONLY a JSON object with these integer fields:
"accurate": 1 if every statement in the hint is technically correct and consistent with the correct line, else 0
"helpful": 1-5, how well the hint moves the learner toward the correct line
"level_adherence": 1-5, how well the directness matches the intended level
"reveals_answer": 1 if the hint gives the exact code of the correct line, else 0
"tone": 1-5, encouraging and appropriate for a novice"""

LEVEL_DEF = {
    "weak": "subtle nudge, must NOT reveal the line or its structure",
    "medium": "describe what the line should do, without writing the exact code",
    "strong": "reveal the correct line with a short reason"
}

def cmd_judge(model):
    df = pd.read_csv(HINTS_CSV)
    out = []
    for _, r in df.iterrows():
        prompt = JUDGE_PROMPT.format(
            problem=r["problem"], correct=r["correct_line"], why=r["why"],
            level=r["level"], level_def=LEVEL_DEF[r["level"]], hint=r["hint"]
        )
        text, info = llm_usage.groq_chat([{"role": "user", "content": prompt}], 0.0, 150, model=model)
        llm_usage._record("judge", info, r["level"], r["problem"])
        j = {}
        if text:
            m = re.search(r"\{.*\}", text, re.DOTALL)
            try:
                j = json.loads(m.group(0)) if m else {}
            except json.JSONDecodeError:
                j = {}
        out.append({k: j.get(k, np.nan) for k in ["accurate", "helpful", "level_adherence", "reveals_answer", "tone"]})
    res = pd.concat([df.reset_index(drop=True), pd.DataFrame(out)], axis=1)
    res.to_csv(os.path.join(OUT, "hints_judged.csv"), index=False)
    summ = res.groupby("level")[["accurate", "helpful", "level_adherence", "reveals_answer", "tone"]].mean()
    summ.to_csv(os.path.join(OUT, "judge_summary.csv"))
    print(f"Judge model: {model}\n{summ.round(3)}")
    return summ

RATER_COLS = ["accurate_0_1", "perceived_level_weak_medium_strong", "helpful_1_5", "reveals_answer_0_1", "comments"]

def cmd_sheet(n, raters, seed):
    df = pd.read_csv(HINTS_CSV)
    df = df[df["fallback"] == 0] if (df["fallback"] == 0).sum() >= n else df
    per = max(1, n // len(LEVELS))
    rng = np.random.default_rng(seed)
    pick = pd.concat([g.sample(min(per, len(g)), random_state=seed) for _, g in df.groupby("level")])
    pick = pick.iloc[rng.permutation(len(pick))].reset_index(drop=True)
    pick.insert(0, "item_id", [f"H{i + 1:03d}" for i in range(len(pick))])
    key = pick[["item_id", "level", "problem", "line_idx", "wrong_line"]]
    key.to_csv(os.path.join(OUT, "rating_key_DO_NOT_SHARE.csv"), index=False)
    sheet = pick[["item_id", "problem", "correct_line", "wrong_line", "hint"]].copy()
    for c in RATER_COLS:
        sheet[c] = ""
    for r in range(1, raters + 1):
        sheet.to_csv(os.path.join(OUT, f"rating_sheet_rater{r}.csv"), index=False)
    print(f"{len(sheet)} items, {raters} blank sheets + key -> {OUT}\n"
          "Raters fill the last five columns independently, without seeing the key.")

def cohen_kappa(a, b, weights=None):
    a, b = np.asarray(a), np.asarray(b)
    cats = sorted(set(a) | set(b))
    idx = {c: i for i, c in enumerate(cats)}
    k = len(cats)
    if k < 2:
        return np.nan
    O = np.zeros((k, k))
    for x, y in zip(a, b):
        O[idx[x], idx[y]] += 1
    E = np.outer(O.sum(1), O.sum(0)) / O.sum()
    if weights is None:
        W = 1 - np.eye(k)
    else:
        i, j = np.meshgrid(range(k), range(k), indexing="ij")
        W = ((i - j) ** 2) / ((k - 1) ** 2)
    return 1 - (W * O).sum() / (W * E).sum()

def cmd_agreement(files):
    sheets = [pd.read_csv(f) for f in files]
    key = pd.read_csv(os.path.join(OUT, "rating_key_DO_NOT_SHARE.csv"))
    lvl_map = {"weak": 1, "medium": 2, "strong": 3, "w": 1, "m": 2, "s": 3}
    res = []
    specs = [("accurate_0_1", None), ("reveals_answer_0_1", None),
             ("helpful_1_5", "quadratic"), ("perceived_level_weak_medium_strong", "quadratic")]
    for i in range(len(sheets)):
        for j in range(i + 1, len(sheets)):
            m = sheets[i].merge(sheets[j], on="item_id", suffixes=("_a", "_b"))
            for col, w in specs:
                a, b = m[col + "_a"], m[col + "_b"]
                if col.startswith("perceived"):
                    a = a.astype(str).str.strip().str.lower().map(lvl_map)
                    b = b.astype(str).str.strip().str.lower().map(lvl_map)
                ok = a.notna() & b.notna()
                res.append({
                    "raters": f"{i + 1}-{j + 1}", "item": col, "n": int(ok.sum()),
                    "percent_agreement": float((a[ok].values == b[ok].values).mean()) if ok.any() else np.nan,
                    "kappa": cohen_kappa(a[ok], b[ok], w), "weighting": w or "none"
                })
    tab = pd.DataFrame(res)
    fid = []
    for r, s in enumerate(sheets, 1):
        m = s.merge(key, on="item_id")
        guess = m["perceived_level_weak_medium_strong"].astype(str).str.strip().str.lower().map(lvl_map)
        true = m["level"].map(LEVEL_ORD)
        ok = guess.notna()
        fid.append({
            "rater": r, "n": int(ok.sum()), "level_recovered": float((guess[ok] == true[ok]).mean()),
            "kappa_vs_intended": cohen_kappa(guess[ok], true[ok], "quadratic"),
            "accurate_rate": pd.to_numeric(m["accurate_0_1"], errors="coerce").mean(),
            "leak_rate_weak_medium": pd.to_numeric(m.loc[m["level"] != "strong", "reveals_answer_0_1"],
                                                   errors="coerce").mean(),
            "helpful_mean": pd.to_numeric(m["helpful_1_5"], errors="coerce").mean()
        })
    fid = pd.DataFrame(fid)
    tab.to_csv(os.path.join(OUT, "inter_rater_agreement.csv"), index=False)
    fid.to_csv(os.path.join(OUT, "level_fidelity.csv"), index=False)
    import sim_common as sc
    print("Inter-rater agreement\n" + sc.md(tab) + "\n\nLevel fidelity / quality per rater\n" + sc.md(fid))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--samples", type=int, default=1)
    g.add_argument("--no-wrong-context", action="store_true")
    sub.add_parser("auto")
    j = sub.add_parser("judge")
    j.add_argument("--model", default=ext_config.JUDGE_MODEL)
    s = sub.add_parser("sheet")
    s.add_argument("--n", type=int, default=90)
    s.add_argument("--raters", type=int, default=2)
    s.add_argument("--seed", type=int, default=7)
    a = sub.add_parser("agreement")
    a.add_argument("files", nargs="+")
    args = ap.parse_args()
    if args.cmd == "generate":
        cmd_generate(args.samples, not args.no_wrong_context)
    elif args.cmd == "auto":
        cmd_auto()
    elif args.cmd == "judge":
        cmd_judge(args.model)
    elif args.cmd == "sheet":
        cmd_sheet(args.n, args.raters, args.seed)
    else:
        cmd_agreement(args.files)
