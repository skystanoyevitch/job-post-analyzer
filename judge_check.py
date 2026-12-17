# judge_check.py: how often does the judge agree with YOU?
import json
from pathlib import Path

from judge import judge_matches

labels = json.loads(Path("judge_labels.json").read_text(encoding="utf-8"))

same_total = same_agreed = 0  # pairs you said mean the same thing
diff_total = diff_agreed = 0  # pairs you said are different
disagreements = []

for item in labels:
    required, returned = item["required"].lower(), item["returned"].lower()
    judge_says_same = len(judge_matches({required}, {returned})) == 1

    if item["same"]:
        same_total += 1
        if judge_says_same:
            same_agreed += 1
    else:
        diff_total += 1
        if not judge_says_same:
            diff_agreed += 1

    if judge_says_same != item["same"]:
        you = "same" if item["same"] else "different"
        judge = "same" if judge_says_same else "different"
        disagreements.append(f"  you: {you:<10} judge: {judge:<10} {item['required']!r} vs {item['returned']!r}")

print(f"Pairs you called SAME:      judge agreed {same_agreed}/{same_total}")
print(f"Pairs you called DIFFERENT: judge agreed {diff_agreed}/{diff_total}")
print("\nDisagreements (look at every one):\n" + ("\n".join(disagreements) or "  none"))