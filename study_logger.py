import csv
import os
import threading
from datetime import datetime

import _bootstrap

_lock = threading.Lock()

def now_iso():
    return datetime.now().isoformat(timespec="milliseconds")

class CsvLog:
    def __init__(self, filename, fields):
        self.path = os.path.join(_bootstrap.DATA_DIR, filename)
        self.fields = list(fields)

    def write(self, **row):
        row.setdefault("ts", now_iso())
        with _lock:
            new = not os.path.exists(self.path) or os.path.getsize(self.path) == 0
            with open(self.path, "a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=self.fields, extrasaction="ignore")
                if new:
                    w.writeheader()
                w.writerow(row)

EVENT_FIELDS = [
    "ts", "session_id", "student_id", "condition", "event",
    "problem_idx", "problem_name", "n_lines", "line_idx",
    "picked", "correct",
    "mistakes_on_line", "hints_on_line", "time_on_line_s", "session_success_rate",
    "hint_level", "hint_shown", "hint_text", "hint_latency_ms",
    "run_hints_used", "run_duration_s",
]

SESSION_FIELDS = ["ts", "session_id", "student_id", "condition", "form_order", "event"]

LLM_FIELDS = [
    "ts", "session_id", "purpose", "model", "level", "problem_name",
    "prompt_tokens", "completion_tokens", "total_tokens",
    "latency_ms", "provider_total_time_s", "cost_usd",
    "ok", "fallback_used", "cache_hit", "error",
]
