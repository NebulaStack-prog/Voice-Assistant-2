"""Small tabular policies. Neither the app nor the experiment needs an ML runtime."""
import math
import random

METHODS = ("epsilon", "ucb", "thompson", "context", "q")


class Agent:
    def __init__(self, method, rng=None, table=None):
        if method not in METHODS:
            raise ValueError(method)
        self.method = method
        self.rng = rng or random.Random()
        self.table = table if table is not None else {}

    def row(self, state, action):
        context = state if self.method in ("context", "q") else "all"
        return self.table.setdefault(context + "/" + action, [0, 0.0])

    def choose(self, state, options):
        rows = {a: self.row(state, a) for a in options}
        if self.method == "thompson":
            scores = {a: self.rng.betavariate(1 + n*v, 1 + n*(1-v))
                      for a, (n, v) in rows.items()}
        else:
            fresh = [a for a, (n, _) in rows.items() if not n]
            if fresh:
                return self.rng.choice(fresh)
            if self.method in ("ucb", "context"):
                total = sum(n for n, _ in rows.values())
                scores = {a: v + math.sqrt(2 * math.log(total) / n)
                          for a, (n, v) in rows.items()}
            elif self.rng.random() < .1:
                return self.rng.choice(list(rows))
            else:
                scores = {a: v for a, (_, v) in rows.items()}
        best = max(scores.values())
        return self.rng.choice([a for a, score in scores.items() if score == best])

    def learn(self, state, action, reward, next_state=None, options=()):
        row = self.row(state, action)
        row[0] += 1
        if self.method == "q":
            future = max((self.row(next_state, a)[1] for a in options), default=0.0)
            row[1] += .3 * (reward + .9 * future - row[1])
        else:
            row[1] += (reward - row[1]) / row[0]
