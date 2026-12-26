"""Generate the finite set of sample states for the standalone Pages build."""
import json
from itertools import permutations
from pathlib import Path

from backend.demo import TASKS, DemoRequest, demo


def export():
    states = {}
    for size in range(len(TASKS) + 1):
        for order in permutations(TASKS, size):
            for choice in [None, *TASKS]:
                if choice in order:
                    continue
                key = ",".join([*order, choice or ""])
                states[key] = demo(DemoRequest(confirmed=list(order), preview=choice))
    return states


if __name__ == "__main__":
    Path("frontend/src/sample.generated.json").write_text(json.dumps(export()))
