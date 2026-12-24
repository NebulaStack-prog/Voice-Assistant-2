"""Run from the root with python -m research.experiment. No user data or network."""
import argparse
import csv
import json
import math
from pathlib import Path
import random
from statistics import mean, stdev
from nesty.academy.curriculum import CATALOG, Progress
from nesty.rl.agents import Agent, METHODS
from nesty.rl.practice import candidates, coverage_reward, LIMIT

TASKS = CATALOG[:45]
ARMS = ("random", "sequential", "nesty", "matched") + METHODS
UNITS = list(dict.fromkeys(t.unit for t in TASKS))
INDEX = {t.key: i for i, t in enumerate(TASKS)}
DAYS = 9


class Memory:
    """Run the real Progress.record and recommend methods without a disk profile."""
    def value(self, key, default, **kwargs):
        return default

    def setValue(self, key, value):
        pass

    def sync(self):
        pass


def trial(seed, method):
    student = random.Random(seed)
    policy = random.Random(seed + 10000000)
    algorithm = "q" if method == "q_new" else method
    agent = Agent(algorithm, policy) if algorithm in METHODS else None
    initial = [student.uniform(.05, .45) for _ in UNITS]
    skill = initial.copy()
    rate = student.uniform(.09, .27)
    decay = student.uniform(.008, .06)
    hint_gain = student.uniform(.3, .95)
    difficulty = [student.uniform(-.12, .22) for _ in TASKS]
    progress = Progress(Memory())
    hits = 0
    repetitions = [0]*len(TASKS)
    reached = DAYS*LIMIT+1
    curve = [mean(skill)]
    for day in range(1, DAYS+1):
        if day > 1:
            skill = [v*(1-decay) for v in skill]
        seen = set()
        for step in range(LIMIT):
            n = (day-1)*LIMIT + step
            if agent or method == "matched":
                state, options = candidates(progress.records, seen, day, TASKS)
                action = agent.choose(state, options) if agent else policy.choice(list(options))
                task = options[action]
            elif method == "random":
                task = policy.choice([t for t in TASKS if t.key not in seen])
            elif method == "sequential":
                task = TASKS[n]
            else:
                task = progress.recommend(day)
            seen.add(task.key)
            i = INDEX[task.key]
            unit = UNITS.index(task.unit)
            probability = min(.98, max(.02, skill[unit]-difficulty[i]+.12*repetitions[i]))
            solved = student.random() < probability
            hits += solved
            progress.record(task, solved, False, today=day)
            if agent:
                future = candidates(progress.records, seen, day, TASKS) if step+1 < LIMIT else (None, ())
                reward = coverage_reward(solved, repetitions[i] == 0) if method == "q_new" else int(solved)
                agent.learn(state, action, reward, *future)
            # Errors receive an explanation. Repeating the exact same item transfers less.
            gain = rate * (1-skill[unit]) * (1 if solved else hint_gain)
            skill[unit] += gain / math.sqrt(1 + repetitions[i])
            repetitions[i] += 1
            if sum(skill)/len(skill) >= .6:
                reached = min(reached, n+1)
        curve.append(mean(skill))
    curve.append(mean(skill)*(1-decay)**7)
    return dict(seed=seed, method=method, unique=sum(n > 0 for n in repetitions), start=curve[0], end=curve[-2], retention=curve[-1],
                gain=curve[-2]-curve[0], accuracy=hits/(DAYS*LIMIT), steps=reached,
                reached=int(reached <= DAYS*LIMIT)), curve


def run(count, seed, folder):
    if count < 10:
        raise ValueError("Use at least ten paired students")
    folder.mkdir(parents=True, exist_ok=True)
    split = count//4
    rows, curves = {}, {}
    for method in ARMS:
        data = [trial(seed+i, method) for i in range(count)]
        rows[method] = [row for row, _ in data]
        curves[method] = list(map(mean, zip(*(c for _, c in data[split:]))))
        print(method, flush=True)
    with (folder/"trials.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows["nesty"][0]))
        writer.writeheader()
        writer.writerows(r for group in rows.values() for r in group)
    scores = {m: mean(r["retention"] for r in rows[m][:split]) for m in METHODS}
    summary = {}
    for m in ARMS:
        group = rows[m][split:]
        delta = [a["retention"]-b["retention"] for a,b in zip(group, rows["nesty"][split:])]
        radius = 1.96*stdev(delta)/math.sqrt(len(delta))
        summary[m] = {k: mean(r[k] for r in group) for k in group[0] if k not in ("seed","method")}
        summary[m]["difference_ci"] = [mean(delta)-radius, mean(delta)+radius]
    report = dict(seed=seed, count=count, selection_count=split, selection=scores,
                  selected=max(scores, key=scores.get), evaluation=summary, curves=curves)
    (folder/"results.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(report["selected"])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=27000)
    parser.add_argument("--out", type=Path, default=Path("research/output"))
    args = parser.parse_args()
    run(args.count, args.seed, args.out)
