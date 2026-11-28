import os
import sys

EXT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(EXT_DIR)

if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if EXT_DIR not in sys.path:
    sys.path.insert(0, EXT_DIR)

os.chdir(ROOT)

DATA_DIR = os.path.join(ROOT, "study_data")
RESULTS_DIR = os.path.join(ROOT, "results")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)
