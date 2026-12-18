<!-- Before -->

# Job Post Analyzer

Turns a messy job posting into clean, structured data (title, work mode, salary,
required skills and more) using an LLM with validated structured outputs, plus an
eval suite that measures how often it's right.

**Demo:** [60-second video](TODO-link) · **Stack:** Python, Claude API, Pydantic, FastAPI, pytest

## Quick start

```bash
git clone https://github.com/YOUR-USERNAME/job-post-analyzer
cd job-post-analyzer
uv sync                                   # installs everything from the lockfile
export ANTHROPIC_API_KEY="sk-ant-..."     # your key; never commit it
uv run fastapi dev api.py                 # then open http://127.0.0.1:8000/docs
```

## Use the API

```bash
curl -X POST http://127.0.0.1:8000/extract \
  -H "Content-Type: application/json" \
  -d '{"posting": "Acme is hiring a remote Applied AI Engineer. Required: Python and SQL. 3+ years. $150k-$190k."}'
```

| Endpoint        | What it does                                         |
| --------------- | ---------------------------------------------------- |
| `GET /health`   | Returns `{"status": "ok"}` when the server is up     |
| `POST /extract` | Takes `{"posting": "..."}`, returns a `JobPost`      |
| `GET /docs`     | Interactive docs, generated from the Pydantic models |

Errors: `422` if the posting is under 50 or over 20,000 characters;
`502` if the model's answer doesn't fit the schema.

## Project structure

```
job-post-analyzer/
├── extract_job.py      # JobPost schema + extract(): the core
├── api.py              # FastAPI front door: POST /extract
├── test_api.py         # API tests, no model calls (uv run pytest)
├── eval.py             # scores the extractor against my hand-checked answers
├── judge.py            # LLM judge for differently worded skills
├── judge_check.py      # how often the judge agrees with my labels
├── postings/           # raw job postings
├── golden/             # my hand-checked answers, one per posting
├── judge_labels.json   # my labels for checking the judge
└── runs/               # every eval run, saved
```

## Results

### Starting point: manual review

I checked the first version by hand on **5 real AI Engineer postings**: **37 of 40 fields
correct**. Each of the 3 errors had a different cause (see Error analysis below).

## Current version: automated eval

**10 hand-labelled postings** (`golden/`), model `claude-haiku-5-5`.

### Exact-match fields: 63/70 (90%)

| Field                  | Correct |
| ---------------------- | :-----: |
| `title`                |  8/10   |
| `company`              |  9/10   |
| `work_mode`            |  9/10   |
| `location`             |  9/10   |
| `salary`               |  9/10   |
| `min_years_experience` |  9/10   |
| `max_years_experience` |  10/10  |

### List fields

| Field                 | Strict pass/fail | Precision | Recall |
| --------------------- | :--------------: | :-------: | :----: |
| `required_skills`     |       2/10       |   0.74    |  0.63  |
| `nice_to_have_skills` |       5/10       |   0.85    |  0.74  |

- **Precision**: of the skills the extractor returned, the share that were actually in the posting.
- **Recall**: of the skills the posting asked for, the share the extractor found.

Strict pass/fail says the extractor got required skills right on only 2 of 10 postings.
Partial credit tells a fuller story: about 3 in 4 returned skills are real, and it finds
about 2 in 3 of the required ones. Same extractor, very different picture.
(Strict and partial scores come from separate runs on the same 10 postings.)

### Error analysis (first version)

| Posting | What went wrong                                 | Cause                                                                    | Fix                                                                     |
| ------- | ----------------------------------------------- | ------------------------------------------------------------------------ | ----------------------------------------------------------------------- |
| 02      | "0–2 years" came back as `0`                    | The schema couldn't hold a range: `years_experience` was a single number | Split into `min_years_experience` and `max_years_experience`            |
| 03      | "Hybrid" came back as `unknown`                 | "Hybrid" was never defined for the model                                 | Added a field description: hybrid = any required in-office days         |
| 04      | "Fluent English" missing from `required_skills` | I hadn't decided whether spoken languages count as skills                | Decided they do, and wrote that rule into the description and my labels |

Error 02 taught me something about evals: an automated check would have scored it as correct,
because my hand-written answer was stuck with the same single-number field.
**An eval can only measure what the schema can represent.**

### LLM judge (experimental)

With the judge matching differently worded skills:

| Field                 | Precision | Recall |
| --------------------- | :-------: | :----: |
| `required_skills`     |   0.70    |  0.64  |
| `nice_to_have_skills` |   0.82    |  0.75  |

These differ from the code-only scores by about as much as two runs normally differ, so
the judge's effect isn't measured yet. `eval.py` calls the extractor again on every run,
so the two runs scored slightly different outputs.
**Judge agreement with my own labels**

| Pairs I labelled as... | Judge agreed |
| ---------------------- | :----------: |
| Same requirement       |     4/7      |
| Different              |     3/8      |

The judge isn't reliable enough to trust yet. Most disagreements (5 of 8) follow one
pattern: a long requirement against a returned skill that covers only part of it("structured outputs and prompt engineering" vs "structured outputs").
I count partial
coverage as different; the judge counts it as the same.

**Next steps:** write the partial-coverage rule into the judge prompt, split compound
requirements into one skill per item in my labels, and save each run's extractions so I
can score the same answers with and without the judge.

## How scoring works

1. **Exact-match fields** are compared after ignoring case, extra spaces and list order.
   Each field passes or fails per posting.
2. **List fields** are scored with precision and recall instead of pass/fail, so finding
   2 of 3 skills scores better than finding none. Skill names are normalised first:
   lowercased, trailing versions removed (`Python 3.11` → `python`), and known aliases
   mapped (`k8s` → `kubernetes`).
3. **An LLM judge handles the leftovers.** If a required skill is missing _and_ an extra
   skill was returned, a second model call decides whether they mean the same thing
   (`docker` = `docker containers`). If there's nothing to pair, the judge isn't called.
4. **The judge's answers are checked, not trusted.** Pairs that don't come from the real
   leftovers, or that reuse a skill, are thrown out, and every accepted pair is printed
   with the judge's reason.
5. **The judge is measured against my own labels** (`judge_check.py`), with agreement
   counted separately for "same" and "different" pairs.
6. **Every run is saved** to `runs/`.

### Known limits

- **10 postings is small.** One posting moves a field's score by 10 percentage points.
- **Each run re-extracts**, so comparing two runs mixes scoring changes with run-to-run
  differences in what the extractor returns.
- **The judge has been checked on 15 labelled pairs**, far short of the 100–200 per
  failure mode recommended before relying on one.
- **Version stripping is a simple rule.** `Web 3` becomes `web`, and `python3` isn't stripped.

### Reproduce

```bash
uv run eval.py          # scores every field, saves a run to runs/
uv run judge_check.py   # judge agreement with my labels
```

## What I learned

- **An eval can only measure what the schema can represent.** "0–2 years" squashed into
  a single number looked correct to an automated check, because my hand-written answer
  had the same limit. I only caught it by reading real outputs.
- **Pass/fail can hide real progress.** Strict scoring said required skills were right on
  2 of 10 postings. Precision and recall showed the real picture: about 3 in 4 returned
  skills were correct, and about 2 in 3 required ones were found.
- **A judge needs checking too.** My LLM judge agreed with me on 4 of 7 "same" pairs and
  3 of 8 "different" pairs. Most disagreements came down to one unwritten rule: does
  covering _part_ of a requirement count?
- **A before/after comparison needs the same inputs.** My first "before" was 1 posting
  and my "after" was 10, so the numbers measured how many postings I'd added, not improvement.

## What's next

- Write the partial-coverage rule into the judge prompt, and re-check agreement
- Split compound requirements into one skill per item in my labels
- Save extractions once and re-score them, so judge on vs. off compares identical answers
