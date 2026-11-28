import random

from config import HINT_LEVELS

HINT_BOOST = {"none": 0.00, "weak": 0.15, "medium": 0.35, "strong": 0.65}
HINT_COST = {"none": 0.00, "weak": 0.10, "medium": 0.30, "strong": 0.40}

MAX_MISTAKES_NORM = 3
MAX_HINTS_NORM = 5
MAX_TIME_NORM = 30.0
MAX_ATTEMPTS_PER_EPISODE = 60

class SimulatedLearner:
    def __init__(self, n_lines=None):
        self.ability = random.uniform(0.1, 0.95)
        self.n_lines = n_lines or random.randint(3, 6)
        self.reset()

    def reset(self):
        self.line_idx = 0
        self.attempts_total = 0
        self.correct_total = 0
        self.mistakes_total = 0
        self.hints_total = 0
        self.line_mistakes = 0
        self.line_time = 0.0
        self.done = False
        return self._state()

    def _success_rate(self):
        if self.attempts_total == 0:
            return 1.0
        return self.correct_total / self.attempts_total

    def _state(self):
        return [
            self._success_rate(),
            min(self.line_mistakes / MAX_MISTAKES_NORM, 1.0),
            min(self.hints_total / MAX_HINTS_NORM, 1.0),
            min(self.line_time / MAX_TIME_NORM, 1.0),
            self.line_idx / self.n_lines,
        ]

    def step(self, hint_level_idx):
        level = HINT_LEVELS[hint_level_idx]
        if level != "none":
            self.hints_total += 1

        p_correct = self.ability + HINT_BOOST[level] - 0.05 * self.line_mistakes
        p_correct = max(0.02, min(0.97, p_correct))

        self.attempts_total += 1
        self.line_time += random.uniform(3, 9)
        correct = random.random() < p_correct

        reward = 0.0

        if correct:
            self.correct_total += 1
            reward += 1.0
            reward -= HINT_COST[level]

            if self._success_rate() > 0.8:
                if level == "strong":
                    reward -= 1.5
                elif level == "weak":
                    reward += 0.5

            if self._success_rate() < 0.4:
                if level == "strong":
                    reward += 1.0
                elif level == "none":
                    reward -= 1.0

            if level == "none":
                reward += 0.3

            self.line_idx += 1
            self.line_mistakes = 0
            self.line_time = 0.0

        else:
            self.mistakes_total += 1
            self.line_mistakes += 1
            reward -= 0.4

            if self.line_mistakes >= 3:
                if level == "none":
                    reward -= 1.0
                elif level == "weak":
                    reward -= 0.5
                elif level == "strong":
                    reward += 0.5

            if level == "none" and self.line_mistakes >= 2:
                reward -= 0.3

        if self.line_idx >= self.n_lines:
            self.done = True
            reward += 2.0

        if self.attempts_total >= MAX_ATTEMPTS_PER_EPISODE:
            self.done = True

        return self._state(), reward, self.done
