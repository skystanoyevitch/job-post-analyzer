# extract_job.py: turn a raw job posting into a validated JobPost
import sys
from typing import Literal

from anthropic import Anthropic
from pydantic import BaseModel, ValidationError, field_validator


class Salary(BaseModel):
    min_usd: int | None
    max_usd: int | None


class JobPost(BaseModel):
    title: str
    company: str
    work_mode: Literal["remote", "hybrid", "onsite", "unknown"]
    location: str | None
    salary: Salary
    required_skills: list[str]
    nice_to_have_skills: list[str]
    years_experience: int | None

    @field_validator("work_mode", mode="before")
    @classmethod
    def lowercase_work_mode(cls, value):
        # The API doesn't guarantee enum casing, so normalise before validating.
        return value.lower() if isinstance(value, str) else value


client = Anthropic()  # reads ANTHROPIC_API_KEY from your environment


def extract(posting: str) -> JobPost | None:
    try:
        response = client.messages.parse(
            model="claude-haiku-5-5",
            max_tokens=1024,
            messages=[{
                "role": "user",
                "content": "Extract the job details from this posting. "
                           "Use null when the posting doesn't say.\n\n" + posting,
            }],
            output_format=JobPost,
        )
    except ValidationError as err:
        # parse() validates before it returns, so a refusal or a max_tokens
        # cut-off lands here rather than as a stop_reason you can inspect.
        print(f"Unusable output ({err.error_count()} validation errors)", file=sys.stderr)
        return None
    return response.parsed_output


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        job = extract(f.read())
    if job:
        print(job.model_dump_json(indent=2))