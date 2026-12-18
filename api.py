# api.py: the front door to your extractor
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from extract_job import JobPost, extract

app = FastAPI(
    title="Job Post Analyzer",
    description="Turns a raw job posting into structured, validated data.",
)


class ExtractRequest(BaseModel):
    posting: str = Field(
        min_length=50,       # shorter than this can't be a real posting
        max_length=20_000,   # longer than this is probably a mistake, and costs money
        description="The full text of one job posting",
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/extract", response_model=JobPost)
def extract_posting(request: ExtractRequest):
    job = extract(request.posting)
    if job is None:  # the model's answer didn't fit JobPost (lesson 0001's ValidationError)
        raise HTTPException(
            status_code=502,
            detail="The model's answer didn't fit the JobPost schema. Try again.",
        )
    return job