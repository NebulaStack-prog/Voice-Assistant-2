"""Paired follow-up. Change only the Q-learning reward, using fresh synthetic profiles."""
import json
import math
from statistics import mean, stdev
from pathlib import Path
from research.experiment import trial


def compare():
    pairs = [(trial(i, "q")[0], trial(i, "q_new")[0]) for i in range(37000, 38000)]
    summary = {}
    for key in ("accuracy", "unique", "retention"):
        diff = [b[key]-a[key] for a,b in pairs]
        radius = 1.96 * stdev(diff) / math.sqrt(len(diff))
        summary[key] = dict(original=mean(a[key] for a,b in pairs),
                            novelty=mean(b[key] for a,b in pairs),
                            paired_ci=[mean(diff)-radius, mean(diff)+radius])
    return summary


if __name__ == "__main__":
    out = Path("research/output")
    out.mkdir(exist_ok=True)
    (out/"reward.json").write_text(json.dumps(compare(),indent=2)+"\n", encoding="utf-8")
