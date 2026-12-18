# test_api.py: check the front door without paying for a single API call
from pathlib import Path

from fastapi.testclient import TestClient

import api
from extract_job import JobPost

client = TestClient(api.app)

POSTING = Path("postings/01.txt").read_text(encoding="utf-8")                 # a real posting
GOLDEN_JOB = JobPost.model_validate_json(Path("golden/01.json").read_text())  # its right answer


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_extract_returns_a_jobpost(monkeypatch):
    monkeypatch.setattr(api, "extract", lambda posting: GOLDEN_JOB)  # stand-in for the model
    response = client.post("/extract", json={"posting": POSTING})
    assert response.status_code == 200
    assert JobPost.model_validate(response.json()) == GOLDEN_JOB      # same object came back out


def test_too_short_posting_is_rejected(monkeypatch):
    monkeypatch.setattr(api, "extract", lambda posting: GOLDEN_JOB)
    response = client.post("/extract", json={"posting": "hi"})
    assert response.status_code == 422  # FastAPI refused it before extract() ever ran


def test_failed_extraction_returns_502(monkeypatch):
    monkeypatch.setattr(api, "extract", lambda posting: None)       # pretend the model's answer didn't fit
    response = client.post("/extract", json={"posting": POSTING})
    assert response.status_code == 502