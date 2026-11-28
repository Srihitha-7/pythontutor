import random

import numpy as np
import torch

import _bootstrap
import learner_env
from learner_env import SimulatedLearner
from dqn_agent import DQNAgent
from config import (HINT_LEVELS, LEARNER_STATE_SIZE, HINT_ACTION_SIZE, EPISODES, BATCH_SIZE,
                    GAMMA, LR, EPSILON_START, EPSILON_MIN, EPSILON_DECAY, HINT_POLICY_WEIGHTS)

FEATURES = ["success_rate", "mistakes", "hints_used", "time_spent", "progress"]
LEVEL_IDX = {l: i for i, l in enumerate(HINT_LEVELS)}

class DQNPolicy:
    def __init__(self, model, mask=None):
        self.model = model
        self.mask = mask or {}

    def __call__(self, state):
        s = list(state)
        for j, v in self.mask.items():
            s[j] = v
        with torch.no_grad():
            q = self.model(torch.FloatTensor(s).unsqueeze(0))
        return int(torch.argmax(q, dim=1).item())

def load_trained_dqn(path=HINT_POLICY_WEIGHTS):
    agent = DQNAgent(state_size=LEARNER_STATE_SIZE, action_size=HINT_ACTION_SIZE)
    agent.model.load_state_dict(torch.load(path, map_location="cpu"))
    agent.model.eval()
    return agent.model

def fixed(level):
    a = LEVEL_IDX[level]
    return lambda state: a

def mistake_ladder(state):
    m = int(round(state[1] * learner_env.MAX_MISTAKES_NORM))
    return min(m, 3)

class RandomPolicy:
    def __init__(self, seed=0):
        self.rng = random.Random(seed)

    def __call__(self, state):
        return self.rng.randrange(HINT_ACTION_SIZE)

def baseline_policies(seed=0):
    return {
        "always_none": fixed("none"),
        "always_weak": fixed("weak"),
        "always_medium": fixed("medium"),
        "always_strong": fixed("strong"),
        "mistake_ladder": mistake_ladder,
        "random": RandomPolicy(seed),
    }

def run_episode(policy, seed, n_lines=None, collect_states=False):
    random.seed(seed)
    L = SimulatedLearner(n_lines=n_lines)
    s = L.reset()
    total, levels, states = 0.0, [], []
    saturated = 0
    while True:
        a = policy(s)
        if collect_states:
            states.append((list(s), a))
        saturated += int(s[2] >= 1.0)
        levels.append(a)
        s, r, done = L.step(a)
        total += r
        if done:
            break
    lv = np.array(levels)
    out = dict(seed=seed, ability=L.ability, n_lines=L.n_lines, total_reward=total,
               completed=int(L.line_idx >= L.n_lines), lines_done=L.line_idx,
               attempts=L.attempts_total, success_rate=L._success_rate(),
               attempts_per_line=L.attempts_total / max(L.line_idx, 1),
               hint_rate=float((lv > 0).mean()), strong_rate=float((lv == 3).mean()),
               mean_level=float(lv.mean()), hints_per_line=float((lv > 0).sum()) / max(L.line_idx, 1),
               hints_feature_saturated=saturated / len(lv))
    if collect_states:
        out["_states"] = states
    return out

def evaluate(policy, n=2000, seed0=10_000, n_lines=None, collect_states=False):
    import pandas as pd
    rows = [run_episode(policy, seed0 + i, n_lines, collect_states) for i in range(n)]
    states = []
    if collect_states:
        for r in rows:
            for s, a in r.pop("_states"):
                states.append((s, a, r["ability"]))
    df = pd.DataFrame(rows)
    return (df, states) if collect_states else df

def train_dqn(seed, episodes=EPISODES, mask_idx=(), mask_value=0.0, learn_every=2,
              target_update_freq=100, memory_capacity=10_000, verbose=False):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    agent = DQNAgent(LEARNER_STATE_SIZE, HINT_ACTION_SIZE, lr=LR, gamma=GAMMA,
                     memory_capacity=memory_capacity, target_update_freq=target_update_freq)

    def m(s):
        s = list(s)
        for j in mask_idx:
            s[j] = mask_value
        return s

    eps = EPSILON_START
    for ep in range(1, episodes + 1):
        L = SimulatedLearner()
        s = m(L.reset())
        step = 0
        while True:
            a = agent.act(s, eps)
            s2, r, done = L.step(a)
            s2 = m(s2)
            agent.remember(s, a, r, s2, done)
            s = s2
            step += 1
            if step % learn_every == 0:
                agent.learn(batch_size=BATCH_SIZE)
            if done:
                break
        eps = max(EPSILON_MIN, eps * EPSILON_DECAY)
        if verbose and ep % 100 == 0:
            print(f"    seed {seed} ep {ep}")
    agent.model.eval()
    return agent.model

def ci95(x):
    x = np.asarray(x, dtype=float)
    if len(x) < 2:
        return float("nan")
    return 1.96 * x.std(ddof=1) / np.sqrt(len(x))

def md(df, index=False, digits=4):
    d = df.reset_index() if index else df
    def f(v):
        if isinstance(v, float):
            return "nan" if v != v else f"{v:.{digits}g}" if abs(v) >= 1e4 or (0 < abs(v) < 1e-3) else f"{round(v, digits)}"
        return str(v)
    head = "| " + " | ".join(map(str, d.columns)) + " |"
    sep = "|" + "|".join("---" for _ in d.columns) + "|"
    body = ["| " + " | ".join(f(v) for v in row) + " |" for row in d.itertuples(index=False)]
    return "\n".join([head, sep] + body)
