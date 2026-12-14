"""Replay two individual genomes with the current rules, without a database."""
import json
import math
from pathlib import Path

from playback import audit
from selection import fitness, race_score
from trial import trial


def replay(path):
    sample = json.loads(path.read_text(encoding="utf-8"))
    result = trial(sample["genome"], sample["terrain"], sample["surface"],
                   record=True, track=True, distance=10.)
    audit(result)
    for key, expected in sample["observed"].items():
        actual = result[key]
        if isinstance(expected, float):
            equal = math.isclose(actual, expected, rel_tol=1e-6, abs_tol=1e-6)
        else:
            equal = actual == expected
        if not equal:
            raise RuntimeError(f"{path.name} {key}: expected {expected}, got {actual}")
    if not math.isclose(result["energy"] + sum(result["bill"].values()), 560., abs_tol=1e-6):
        raise RuntimeError("Energy ledger does not balance")
    print(f"{sample['surface']:<8} gen {sample['generation']:>3}  "
          f"{result['status']:<6}  {result['x']:>7.3f} m  {result['seconds']:>5.2f} s  "
          f"penalty {result['progress']['penalty']:.4f}  "
          f"score {race_score(result):.4f} -> {fitness(result):.4f}")


if __name__ == "__main__":
    for name in ("rubber", "concrete"):
        replay(Path(__file__).resolve().parent / "examples" / (name + ".json"))
