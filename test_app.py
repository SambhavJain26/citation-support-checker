import json
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from openai import APITimeoutError

import app as checker

DOI = "10.1103/physrevlett.116.061102"
PASSAGE = "The signal came from two black holes."
REQUEST = {"sentence": "Two black holes produced the signal.", "doi": DOI}
WORK = {
    "id": "https://openalex.org/W123",
    "title": "Observation of a signal",
    "publication_year": 2016,
    "abstract_inverted_index": {
        word: [position] for position, word in reversed(list(enumerate(PASSAGE.split())))
    },
}


@pytest.fixture(autouse=True)
def no_upstream_calls(monkeypatch):
    def unexpected_call(*args, **kwargs):
        pytest.fail("Tests must mock all upstream calls.")

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(checker.httpx, "get", unexpected_call)
    monkeypatch.setattr(checker, "OpenAI", unexpected_call)


@pytest.fixture
def upstreams(monkeypatch):
    fetch = Mock()
    model = Mock()
    monkeypatch.setattr(checker.httpx, "get", fetch)
    monkeypatch.setattr(checker, "judge", model)
    fetch.return_value = work_response()
    return fetch, model


def work_response(status=200, payload=WORK):
    return httpx.Response(
        status, json=payload, request=httpx.Request("GET", checker.OPENALEX_URL + DOI)
    )


def submit():
    return checker.check_citation(checker.CheckRequest(**REQUEST))


@pytest.mark.parametrize(
    ("verdict", "quote"),
    [("supported", PASSAGE), ("not_supported", PASSAGE),
     ("supported", "  THE SIGNAL\nCAME FROM TWO BLACK HOLES.  ")],
)
def test_accepts_real_quote(upstreams, verdict, quote):
    _, model = upstreams
    model.return_value = checker.ModelJudgment(verdict=verdict, quote=quote, reason="Evidence.")
    result = submit()
    assert result.verdict == verdict
    assert result.quote == quote
    assert not result.guard_changed
    model.assert_called_once_with(REQUEST["sentence"], PASSAGE)


@pytest.mark.parametrize("quote", ["The abstract never said this.", "", " \t"])
def test_downgrades_support_without_real_quote(upstreams, quote):
    _, model = upstreams
    model.return_value = checker.ModelJudgment(verdict="supported", quote=quote, reason="Claim.")
    result = submit()
    assert result.verdict == "cant_tell"
    assert result.quote == ""
    assert result.reason == "quote not found in abstract"
    assert result.guard_changed


def test_drops_an_unverified_quote_from_a_negative_verdict(upstreams):
    _, model = upstreams
    model.return_value = checker.ModelJudgment(
        verdict="not_supported", quote="A different quote.", reason="Claim."
    )
    result = submit()
    assert result.verdict == "not_supported"
    assert result.quote == ""
    assert result.guard_changed


def test_no_abstract_skips_model(upstreams):
    fetch, model = upstreams
    fetch.return_value = work_response(payload={**WORK, "abstract_inverted_index": None})
    result = submit()
    assert result.verdict == "cant_tell"
    assert result.reason == "OpenAlex has no abstract for this paper."
    assert result.paper.title == WORK["title"]
    assert not result.guard_changed
    model.assert_not_called()


@pytest.mark.parametrize(
    ("status", "reason"),
    [(404, "DOI not found in OpenAlex."), (429, "OpenAlex rate limit reached. Try again later."),
     (503, "OpenAlex returned HTTP 503.")],
)
def test_openalex_http_errors(upstreams, status, reason):
    fetch, model = upstreams
    fetch.return_value = work_response(status)
    result = submit()
    assert result.verdict == "cant_tell"
    assert result.reason == reason
    assert result.paper is None
    model.assert_not_called()


@pytest.mark.parametrize(
    ("error", "reason"),
    [(httpx.ConnectError("network"), "Could not reach OpenAlex."),
     (httpx.ReadTimeout("time"), "OpenAlex lookup timed out.")],
)
def test_openalex_transport_errors(upstreams, error, reason):
    fetch, model = upstreams
    fetch.side_effect = error
    result = submit()
    assert result.verdict == "cant_tell"
    assert result.reason == reason
    model.assert_not_called()


def test_rebuilds_word_order_and_repeated_words():
    assert checker.rebuild_abstract({"waves": [1, 3], "and": [2], "More": [0]}) == (
        "More waves and waves"
    )


def test_abstract_with_gaps_skips_model(upstreams):
    fetch, model = upstreams
    fetch.return_value = work_response(payload={**WORK, "abstract_inverted_index": {"a": [1]}})
    result = submit()
    assert result.verdict == "cant_tell"
    assert result.reason == "OpenAlex returned an incomplete abstract index."
    model.assert_not_called()


@pytest.fixture
def model_api(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-credential")
    monkeypatch.setattr(checker.httpx, "get", Mock(return_value=work_response()))
    client_factory = Mock()
    monkeypatch.setattr(checker, "OpenAI", client_factory)
    client_factory.return_value = context = Mock()
    client = Mock()
    context.__enter__ = Mock(return_value=client)
    context.__exit__ = Mock(return_value=False)
    return client_factory, client.responses.create


def test_post_check_happy_path(model_api):
    client_factory, create = model_api
    create.return_value = SimpleNamespace(
        status="completed",
        output_text=json.dumps({"verdict": "supported", "quote": PASSAGE, "reason": "The source agrees."}),
    )
    response = TestClient(checker.app).post("/check", json=REQUEST)
    assert response.status_code == 200
    assert response.json() == {
        "verdict": "supported", "quote": PASSAGE, "reason": "The source agrees.",
        "paper": {"title": WORK["title"], "year": WORK["publication_year"], "link": WORK["id"]},
        "guard_changed": False,
    }
    client_factory.assert_called_once_with(api_key="test-only-credential", timeout=20.0, max_retries=0)
    create.assert_called_once()
    params = create.call_args.kwargs
    assert params["text"]["format"]["strict"] is True
    assert params["text"]["format"]["schema"]["additionalProperties"] is False
    assert json.loads(params["input"]) == {"sentence": REQUEST["sentence"], "abstract": PASSAGE}


@pytest.mark.parametrize(
    ("status", "output", "reason"),
    [("incomplete", "", "The model returned no complete judgment."),
     ("completed", "not JSON", "The model returned an invalid judgment.")],
)
def test_incomplete_or_invalid_model_response(model_api, status, output, reason):
    _, create = model_api
    create.return_value = SimpleNamespace(status=status, output_text=output)
    result = submit()
    assert result.verdict == "cant_tell"
    assert result.reason == reason
    assert result.paper is not None


def test_model_timeout(model_api):
    _, create = model_api
    create.side_effect = APITimeoutError(request=httpx.Request("POST", "https://example.test"))
    result = submit()
    assert result.verdict == "cant_tell"
    assert result.reason == "The model request timed out."


def test_missing_model_key(monkeypatch):
    monkeypatch.setattr(checker.httpx, "get", Mock(return_value=work_response()))
    result = submit()
    assert result.verdict == "cant_tell"
    assert "OPENAI_API_KEY" in result.reason


def test_invalid_doi_returns_validation_error():
    response = TestClient(checker.app).post("/check", json={**REQUEST, "doi": "not a doi"})
    assert response.status_code == 422


def test_doi_url_and_case_normalized(upstreams):
    fetch, _ = upstreams
    fetch.return_value = work_response(404)
    TestClient(checker.app).post("/check", json={**REQUEST, "doi": " https://doi.org/" + DOI.upper()})
    fetch.assert_called_once_with(
        checker.OPENALEX_URL + DOI, headers={"User-Agent": "citation-support-checker"}, timeout=10.0
    )


def test_home_serves_form():
    response = TestClient(checker.app).get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert '<textarea id="sentence"' in response.text
    assert '<input id="doi"' in response.text
    assert '<mark id="quote"' in response.text
