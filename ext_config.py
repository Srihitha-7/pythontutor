import os

CONDITIONS = ["adaptive", "ladder", "fixed_medium", "no_hint", "random"]

PRICING_USD_PER_M = {
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "llama-3.1-8b-instant": (0.05, 0.08),
}
DEFAULT_PRICE = (0.59, 0.79)

JUDGE_MODEL = os.environ.get("ADAPTCODE_JUDGE_MODEL", "llama-3.1-8b-instant")

EVENTS_CSV = "events.csv"
SESSIONS_CSV = "sessions.csv"
LLM_CALLS_CSV = "llm_calls.csv"
KNOWLEDGE_CSV = "knowledge_tests.csv"
SURVEY_CSV = "extended_survey.csv"
FOLLOWUP_CSV = "followup_behaviour.csv"
ALLOCATION_CSV = "allocation.csv"
LAB_OUTCOMES_CSV = "lab_outcomes.csv"
