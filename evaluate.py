"""Score findings against checked-in ground truth using rule, file and line."""
from collections import Counter
import json
from pathlib import Path
import sys

from analyzer import analyze_project


def evaluate(root):
    expected = Counter(map(tuple, json.loads((root / "ground-truth.json").read_text())))
    analysis = analyze_project(root)
    observed = Counter((finding["ruleId"], finding["evidence"][0]["file"], finding["evidence"][0]["line"])
                       for finding in analysis["findings"])
    tp = sum((expected & observed).values())
    fp = sum((observed - expected).values())
    fn = sum((expected - observed).values())
    return {"tp": tp, "fp": fp, "fn": fn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("fixtures/showcase")
    report = evaluate(root)
    print(json.dumps(report, indent=2))
    sys.exit(bool(report["fp"] or report["fn"]))
