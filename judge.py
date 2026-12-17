# ask a model whether leftover skills mean the same thing
from anthropic import Anthropic
from pydantic import BaseModel, ValidationError

client = Anthropic()


class Pair(BaseModel):
    reason: str    # first, so the judge explains itself before it decides
    required: str  # a skill from the "missed" list
    returned: str  # a skill from the "extra" list that means the same thing


class Matches(BaseModel):
    pairs: list[Pair]


JUDGE_PROMPT = """You are checking the output of a job-posting extractor.

Required skills it seems to have MISSED:
{missing}

Skills it returned that weren't on the required list:
{extra}

Pair up items that mean the same requirement, even when worded differently.
- Same: "aws" and "amazon web services experience"
- Same: "ml" and "machine learning"
- Same: "debugging" and "debugging and troubleshooting"
- NOT the same: "java" and "javascript"
- NOT the same: "react" and "react native"
Pair them when one is a shorter, longer or reworded version of the other. Use each item at most once.
If nothing matches, return an empty list.

The {missing} and {extra} slots have to stay exactly as written, curly braces included."""


def judge_matches(missing, extra):
    if not missing or not extra:
        return []  # nothing could pair up, so don't pay for an API call

    try:
        response = client.messages.parse(
            model="claude-haiku-5-5",
            max_tokens=1024,
            messages=[{"role": "user", "content": JUDGE_PROMPT.format(
                missing="\n".join(f"- {s}" for s in sorted(missing)),
                extra="\n".join(f"- {s}" for s in sorted(extra)),
            )}],
            output_format=Matches,
        )
    except ValidationError:
        return []  # judge failed: fall back to the strict score

    # Don't trust the judge blindly: keep only pairs made of real leftovers,
    # and use each item once.

    parsed = response.parsed_output
    if parsed is None:
        return []
    kept, used = [], set()
    for pair in parsed.pairs:
        required, returned = pair.required.strip().lower(), pair.returned.strip().lower()
        if required in missing and returned in extra and required not in used and returned not in used:
            kept.append(Pair(reason=pair.reason, required=required, returned=returned))
            used.update({required, returned})
    return kept