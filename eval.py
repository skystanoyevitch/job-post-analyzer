# eval.py: score extract_job.py against your hand-labelled answers
import json
import re
from datetime import datetime
from pathlib import Path

from extract_job import JobPost, extract
from judge import judge_matches


FIELDS = list(JobPost.model_fields)  # every top-level field in your schema

# Different spellings that mean the same skill. Add to this as you find them.
ALIASES = {
    "postgres": "postgresql",
    "k8s": "kubernetes",
    "amazon web services": "aws",
    "js": "javascript",
    "ts": "typescript",
    "sql": "basic sql",
    "sso": "sso/security standards",
}


def normalise(value):
    # Compare meaning, not formatting: case, spacing and list order don't count.
    if isinstance(value, str):
        return value.strip().lower()
    if isinstance(value, list):
        return sorted((normalise(v) for v in value), key=repr)
    if isinstance(value, dict):
        return {k: normalise(v) for k, v in value.items()}
    return value


def normalise_skill(skill):
    skill = skill.strip().lower()                      # "  Python 3.11" -> "python 3.11"
    skill = re.sub(r"\s+\d+(\.\d+)*\+?$", "", skill)   # drop a trailing version -> "python"
    return ALIASES.get(skill, skill)                   # "k8s" -> "kubernetes"


def score_list(expected, got):
    want = {normalise_skill(s) for s in expected}  # what the posting really asks for
    have = {normalise_skill(s) for s in got}       # what the model returned
    missing = want - have                          # required, but not found by code
    extra = have - want                            # returned, but not matched by code

    # New in 0004: ask the judge about the leftovers code couldn't match.
    pairs = judge_matches(missing, extra)
    for pair in pairs:
        missing.discard(pair.required)  # it was found after all, just worded differently
        extra.discard(pair.returned)

    precision = (len(have) - len(extra)) / len(have) if have else 1.0
    recall = (len(want) - len(missing)) / len(want) if want else 1.0
    return precision, recall, missing, extra, pairs


def change_label(now, before):
    if before is None:
        return "new"
    diff = round(now - before, 2)
    return f"{diff:+g}" if diff else ""


def main():
    cases = sorted(Path("golden").glob("*.json"))
    passed = {}       # exact-match field -> how many cases matched
    list_scores = {}  # list field -> [(precision, recall), ...] one pair per case
    failures = []
    judged = []       # every pair the judge matched, so you can check its work


    for gold_file in cases:
        case = gold_file.stem  # "03"
        expected = json.loads(gold_file.read_text(encoding="utf-8"))
        job = extract(Path(f"postings/{case}.txt").read_text(encoding="utf-8"))
        got = job.model_dump() if job else {}  # a failed call fails every field

        for field in FIELDS:
            if isinstance(expected[field], list):
                precision, recall, missing, extra, pairs = score_list(expected[field], got.get(field) or [])
                list_scores.setdefault(field, []).append((precision, recall))
                for pair in pairs:
                    judged.append(f"{case} · {field} · {pair.required!r} = {pair.returned!r} · {pair.reason}")
                if missing or extra:
                    failures.append(f"{case} · {field} · missing {sorted(missing)} · extra {sorted(extra)}")
            else:
                matched = normalise(got.get(field)) == normalise(expected[field])
                passed[field] = passed.get(field, 0) + (1 if matched else 0)
                if not matched:
                    failures.append(f"{case} · {field} · expected {expected[field]!r} · got {got.get(field)!r}")

    # Compare with the last saved run, so you can see what a change did.
    runs = sorted(Path("runs").glob("*.json"))
    before = json.loads(runs[-1].read_text()) if runs else {}
    n = len(cases)

    print("Exact-match fields")
    for field, count in passed.items():
        print(f"  {field:<22}{count:>3}/{n}  {change_label(count, before.get('passed', {}).get(field))}")

    print("\nList fields (average across cases)")
    averages = {}
    for field, pairs in list_scores.items():
        precision = sum(p for p, _ in pairs) / len(pairs)
        recall = sum(r for _, r in pairs) / len(pairs)
        averages[field] = {"precision": precision, "recall": recall}
        old = before.get("lists", {}).get(field, {})
        print(f"  {field:<22}precision {precision:.2f} {change_label(precision, old.get('precision')):>5}"
              f"   recall {recall:.2f} {change_label(recall, old.get('recall')):>5}")

    print("\nJudge matched (read these: do you agree?):\n" + ("\n".join(judged) or "none"))
    print("\nFailures:\n" + ("\n".join(failures) or "none"))
    Path("runs").mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    Path(f"runs/{stamp}.json").write_text(json.dumps(
        {"passed": passed, "lists": averages, "cases": n, "failures": failures}, indent=2))


if __name__ == "__main__":
    main()