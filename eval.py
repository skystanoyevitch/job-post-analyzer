# eval.py: score extract_job.py against your hand-labelled answers
import json
from datetime import datetime
from pathlib import Path

from extract_job import JobPost, extract

FIELDS = list(JobPost.model_fields)  # every top-level field in your schema


def normalise(value):
    # Compare meaning, not formatting: case, spacing and list order don't count.
    if isinstance(value, str):
        return value.strip().lower()
    if isinstance(value, list):
        return sorted(normalise(v) for v in value)
    if isinstance(value, dict):
        return {k: normalise(v) for k, v in value.items()}
    return value


def main():
    cases = sorted(Path("golden").glob("*.json"))
    passed = {field: 0 for field in FIELDS}
    failures = []

    for gold_file in cases:
        case = gold_file.stem  # "03"
        expected = json.loads(gold_file.read_text(encoding="utf-8"))
        job = extract(Path(f"postings/{case}.txt").read_text(encoding="utf-8"))
        got = job.model_dump() if job else {}  # a failed call fails every field

        for field in FIELDS:
            if normalise(got.get(field)) == normalise(expected[field]):
                passed[field] += 1
            else:
                failures.append(f"{case} · {field} · expected {expected[field]!r} · got {got.get(field)!r}")

    # Compare with the last saved run, so you can see what a change did.
    runs = sorted(Path("runs").glob("*.json"))
    before = json.loads(runs[-1].read_text())["passed"] if runs else {}

    n = len(cases)
    print(f"{'field':<22}{'pass':>6}  change")
    for field in FIELDS:
        change = passed[field] - before[field] if field in before else None
        mark = "new" if change is None else f"{change:+d}" if change else ""
        print(f"{field:<22}{passed[field]:>4}/{n}  {mark}")
    total, possible = sum(passed.values()), n * len(FIELDS)
    print(f"{'overall':<22}{total:>4}/{possible}  ({total / possible:.0%})")
    print("\nFailures:\n" + ("\n".join(failures) or "none"))

    Path("runs").mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    Path(f"runs/{stamp}.json").write_text(json.dumps({"passed": passed, "cases": n, "failures": failures}, indent=2))


if __name__ == "__main__":
    main()