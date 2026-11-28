import argparse
import csv
import os
import random
import sys
from pathlib import Path

import numpy as np
import torch
from scipy.stats import wilcoxon

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from learner_env import SimulatedLearner, MAX_MISTAKES_NORM
from dqn_agent import DQNAgent
from config import LEARNER_STATE_SIZE, HINT_ACTION_SIZE, HINT_POLICY_WEIGHTS

def load_dqn():
    agent = DQNAgent(LEARNER_STATE_SIZE, HINT_ACTION_SIZE)

    model_path = Path(__file__).resolve().parent / HINT_POLICY_WEIGHTS

    print("Loading DQN model from:", model_path)
    print("Model exists:", model_path.exists())

    agent.model.load_state_dict(torch.load(model_path, map_location="cpu"))
    agent.model.eval()

    def dqn_policy(state):
        with torch.no_grad():
            q = agent.model(torch.FloatTensor(state).unsqueeze(0))
        return int(torch.argmax(q, dim=1).item())

    return dqn_policy

def static_medium(state):
    return 2

def rule_based_ladder(state):
    mistakes = int(round(state[1] * MAX_MISTAKES_NORM))
    return min(mistakes, 3)

def run_learner(policy, seed):
    random.seed(seed)
    learner = SimulatedLearner()
    state = learner.reset()
    total_reward, levels = 0.0, []
    done = False
    while not done:
        action = policy(state)
        levels.append(action)
        state, reward, done = learner.step(action)
        total_reward += reward
    return {
        "ability": learner.ability,
        "reward": total_reward,
        "attempts_per_line": learner.attempts_total / max(learner.line_idx, 1),
        "mean_hint_level": float(np.mean(levels)),
    }

def evaluate(policy, n):
    return [run_learner(policy, 10_000 + i) for i in range(n)]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--learners", type=int, default=2000)
    n = ap.parse_args().learners

    policies = {
        "DQN (ours)": load_dqn(),
        "Rule-based ladder": rule_based_ladder,
        "Static (always medium)": static_medium,
    }
    results = {name: evaluate(p, n) for name, p in policies.items()}

    abilities = np.array([r["ability"] for r in results["DQN (ours)"]])
    low, high = np.quantile(abilities, [1 / 3, 2 / 3])

    rows = []
    for name, res in results.items():
        reward = np.array([r["reward"] for r in res])
        level = np.array([r["mean_hint_level"] for r in res])
        rows.append({
            "Policy": name,
            "Mean reward": round(reward.mean(), 2),
            "Attempts per line": round(np.mean([r["attempts_per_line"] for r in res]), 2),
            "Hint level, weakest third": round(level[abilities <= low].mean(), 2),
            "Hint level, strongest third": round(level[abilities > high].mean(), 2),
        })

    print(f"\nComparison on {n} simulated learners (hint level: 0 = none ... 3 = strong)\n")
    header = list(rows[0])
    print(" | ".join(f"{h:>26}" for h in header))
    for r in rows:
        print(" | ".join(f"{str(r[h]):>26}" for h in header))

    dqn = np.array([r["reward"] for r in results["DQN (ours)"]])
    print()
    for name in ["Rule-based ladder", "Static (always medium)"]:
        other = np.array([r["reward"] for r in results[name]])
        print(f"DQN vs {name}: paired Wilcoxon p = {wilcoxon(dqn, other).pvalue:.2e}")

    with open("baseline_comparison.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)
    print("\nSaved -> baseline_comparison.csv")
