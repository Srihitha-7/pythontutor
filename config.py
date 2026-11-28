import os

GRID_SIZE = 8
CELL_SIZE = 118
WIDTH = GRID_SIZE * CELL_SIZE
HEIGHT = GRID_SIZE * CELL_SIZE

HINT_LEVELS = ["none", "weak", "medium", "strong"]

LEARNER_STATE_SIZE = 5
HINT_ACTION_SIZE = len(HINT_LEVELS)

EPISODES = 500
BATCH_SIZE = 64
GAMMA = 0.99
LR = 0.001

EPSILON_START = 1.0
EPSILON_MIN = 0.05
EPSILON_DECAY = 0.995

DEVICE = "cpu"

HINT_POLICY_WEIGHTS = "hint_policy.pt"

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")
