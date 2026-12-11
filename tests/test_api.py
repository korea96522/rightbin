"""HTTP contract: search, judge, ledger, and neighbourhood settings."""

from __future__ import annotations

import pytest

from rightbin.app import create_app


@pytest.fixture()
def client(tmp_path):
    app = create_app(db_path=tmp_path / "test.db")
    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client


def test_health_reports_catalog_size(client):
    body = client.get("/api/health").get_json()
    assert body["ok"] is True
    assert body["items"] >= 90
    assert body["profiles"] >= 30


def test_search_accepts_initial_consonants(client):
    body = client.get("/api/search?q=ㅍㅌㅂ").get_json()
    names = [row["name"] for row in body["results"]]
    assert names and "페트병" in names[0]


def test_search_empty_query_returns_nothing(client):
    assert client.get("/api/search?q=").get_json()["results"] == []


def test_item_detail_returns_questions_and_verdict(client):
    body = client.get("/api/item/pet-water").get_json()
    assert body["item"]["id"] == "pet-water"
    assert body["verdict"]["route"] == "RECYCLE"
    assert len(body["questions"]) == 2
    assert all(question["answer"] is None for question in body["questions"])


def test_item_detail_accepts_answer_query(client):
    body = client.get('/api/item/pet-water?answers={"q_soiled":"heavy"}').get_json()
    assert body["verdict"]["route"] == "GENERAL"
    assert body["answers"]["q_soiled"] == "heavy"


def test_unknown_item_is_404(client):
    response = client.get("/api/item/does-not-exist")
    assert response.status_code == 404
    assert response.get_json()["error"] == "unknown_item"


def test_judge_endpoint_requires_item(client):
    response = client.post("/api/judge", json={})
    assert response.status_code == 400


def test_judge_endpoint_returns_alternatives(client):
    body = client.post("/api/judge", json={"itemId": "pet-water", "answers": {"q_soiled": "heavy"}}).get_json()
    assert body["verdict"]["route"] == "GENERAL"
    assert body["verdict"]["alternatives"]


def test_logging_updates_stats(client):
    logged = client.post("/api/log", json={"itemId": "pet-water", "answers": {"q_soiled": "clean"}})
    assert logged.status_code == 200
    body = logged.get_json()
    assert body["logged"]["id"] == 1
    assert body["stats"]["totalVerdicts"] == 1
    stats = client.get("/api/stats").get_json()
    assert stats["totalVerdicts"] == 1
    assert stats["divertedG"] > 0
    assert stats["streakDays"] == 1
    assert len(stats["series"]) == 7


def test_recent_returns_newest_first(client):
    client.post("/api/log", json={"itemId": "pet-water"})
    client.post("/api/log", json={"itemId": "box-styro"})
    entries = client.get("/api/log?limit=5").get_json()["entries"]
    assert [entry["itemId"] for entry in entries] == ["box-styro", "pet-water"]


def test_settings_roundtrip_changes_verdict(client):
    defaults = client.get("/api/settings").get_json()
    assert defaults["overrides"]["pet_separate"] is True

    saved = client.put("/api/settings", json={"overrides": {"pet_separate": False, "unknown": True}}).get_json()
    assert saved["overrides"]["pet_separate"] is False
    assert "unknown" not in saved["overrides"]

    verdict = client.get("/api/item/pet-water").get_json()["verdict"]
    assert verdict["bin"] == "플라스틱류"
    assert verdict["appliedOverrides"]


def test_settings_rejects_non_object(client):
    assert client.put("/api/settings", json={"overrides": "nope"}).status_code == 400


def test_factors_are_exposed_with_sources(client):
    body = client.get("/api/factors").get_json()
    assert "PET" in body["factors"]
    assert body["factors"]["PET"]["basis"]
    assert body["equivalences"]["note"]


def test_index_page_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "RightBin" in html
    assert "분리배출" in html
