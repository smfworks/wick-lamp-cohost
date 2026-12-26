"""The JSONL turn log: every turn (who, text, time, outcome) on one line.

This log is what we replay to tune prompts, and it doubles as the demo
evidence for the submission pack.
"""

import json
import time
from pathlib import Path


class TurnLog:
    def __init__(self, path):
        self.path = Path(path)

    def write(self, who, text, outcome=None, segment=None, brain=None):
        row = {"ts": round(time.time(), 3), "who": who, "text": text}
        if outcome is not None:
            row["outcome"] = outcome
        if segment is not None:
            row["segment"] = segment
        if brain is not None:
            row["brain"] = brain
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    def rows(self):
        if not self.path.exists():
            return []
        return [
            json.loads(line)
            for line in self.path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    @property
    def count(self):
        return len(self.rows())
