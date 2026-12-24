"""Per-profile training. The policy sees attempts, never the learner's text or elapsed time."""
import json
import math
from datetime import date

from nesty.academy.curriculum import CATALOG
from nesty.rl.agents import Agent

LABELS = {"next": "По порядку", "review": "Повторение", "stretch": "Шаг вперёд"}
LIMIT = 5
METHOD = "q"
KEY = "course/smart-v1/"


def coverage_reward(independent, unseen):
    """Reward an independent solution and exposure to an untried task equally."""
    return .5 * int(independent) + .5 * int(unseen)


def candidates(records, seen, day, catalog=CATALOG):
    """Offer the first unfinished task and a nearby alternative in the same unit."""
    options = {}
    reviews = []
    for task in catalog:
        if task.key in seen:
            continue
        row = records.get(task.key)
        if row and row[0]:
            reviews.append((task, row))
        if not row or not row[4]:
            if "next" not in options:
                options["next"] = task
            elif "stretch" not in options and task.unit == options["next"].unit:
                options["stretch"] = task
    if reviews:
        reviews.sort(key=lambda pair: (pair[1][3] > day, (pair[1][1]+1)/(pair[1][0]+2), pair[1][3]))
        for task, _ in reviews:
            if task not in options.values():
                options["review"] = task
                break
    if not options:
        raise ValueError("No tasks left")
    if not records:
        return "start", {"next": options["next"]}
    unit = next(iter(options.values())).unit
    attempted = [records[t.key] for t in catalog if t.unit == unit and t.key in records]
    hits = sum(r[1] for r in attempted)
    attempts = sum(r[0] for r in attempted)
    level = "new" if not attempts else "steady" if hits/attempts >= .7 else "learning"
    due = any(row[3] <= day for _, row in reviews)
    return level + ("-due" if due else "-fresh"), options


def load_table(settings, key):
    try:
        table = json.loads(settings.value(key, "{}"))
        if isinstance(table, dict) and all(
            isinstance(row, list) and len(row) == 2 and type(row[0]) is int and 0 <= row[0] <= 10**9
            and type(row[1]) in (int, float) and 0 <= row[1] <= 10 and math.isfinite(row[1])
            for row in table.values()
        ):
            return table
    except (ValueError, TypeError):
        pass
    return {}


class Practice:
    def __init__(self, progress, method=METHOD, rng=None):
        self.progress = progress
        self.key = KEY + method
        self.agent = Agent(method, rng, load_table(progress.settings, self.key))
        self.seen = set()
        self.results = []
        self.history = []
        self.pending = False

    def options(self):
        return candidates(self.progress.records, self.seen, date.today().toordinal())

    def draw(self):
        if self.pending or len(self.seen) >= LIMIT:
            raise ValueError("Finish the current exercise or session first")
        self.state, options = self.options()
        self.action = self.agent.choose(self.state, options)
        self.task = options[self.action]
        self.unseen = self.task.key not in self.progress.records
        self.seen.add(self.task.key)
        self.history.append((self.task.topic, LABELS[self.action]))
        self.pending = True
        return self.task

    def answer(self, independent):
        if not self.pending:
            return
        self.pending = False
        reward = coverage_reward(independent, self.unseen)
        self.results.append(int(independent))
        following = self.options() if len(self.seen) < LIMIT else (None, ())
        self.agent.learn(self.state, self.action, reward, *following)
        self.progress.settings.setValue(self.key, json.dumps(self.agent.table))
        self.progress.settings.sync()

    def skip(self):
        if self.pending:
            self.results.append(None)
            self.pending = False

    def summary(self):
        names = {1: "Самостоятельно", 0: "На повторение", None: "Пропущено"}
        details = [f"{i}. {topic} · {reason}\n{names[result]}"
                   for i, ((topic, reason), result) in enumerate(zip(self.history, self.results), 1)]
        return (f"Умная практика завершена. Самостоятельно с первой попытки – {self.results.count(1)} "
                f"из {LIMIT}. С ошибкой или подсказкой – {self.results.count(0)}. "
                f"Без ответа – {self.results.count(None)}.\n\n" + "\n\n".join(details))
