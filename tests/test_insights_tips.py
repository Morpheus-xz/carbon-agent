"""Tests for /insights, /tips, /simulate — Gemini is mocked."""


def _post(client, category="transport", subtype="car_petrol_km", amount=100):
    return client.post(
        "/entries",
        json={"category": category, "subtype": subtype, "amount": amount},
    )


def test_insights_no_entries_returns_friendly_prompt_no_gemini_call(
    client, mock_gemini
):
    r = client.get("/insights")
    assert r.status_code == 200
    assert "first activity" in r.json()["headline"].lower()
    mock_gemini.assert_not_called()


def test_insights_with_entries_calls_gemini_and_returns_narrative(
    client, mock_gemini
):
    mock_gemini.return_value = {
        "headline": "Nice progress on your footprint!",
        "narrative": "Transport is your biggest driver. Try the train next week.",
    }
    _post(client)
    r = client.get("/insights")
    assert r.status_code == 200
    body = r.json()
    assert body["headline"] == "Nice progress on your footprint!"
    assert body["top_contributor"] == "transport"
    mock_gemini.assert_called_once()


def test_insights_gemini_failure_returns_502(client, mock_gemini):
    mock_gemini.side_effect = RuntimeError("model down")
    _post(client)
    r = client.get("/insights")
    assert r.status_code == 502


def test_tips_returns_five_tips_from_mock(client, mock_gemini):
    mock_gemini.return_value = {
        "tips": [
            {
                "title": f"Tip {i}",
                "impact_kg_co2e_per_year": 100.0,
                "effort": "low",
                "explanation": "Do this.",
            }
            for i in range(5)
        ]
    }
    _post(client)
    r = client.get("/tips")
    assert r.status_code == 200
    assert len(r.json()["tips"]) == 5


def test_simulate_endpoint_returns_correct_savings(client):
    r = client.post(
        "/simulate",
        json={
            "category": "transport",
            "subtype": "car_petrol_km",
            "current_amount": 50,
            "new_amount": 10,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["percent_reduction"] == 80.0
    assert body["saved_co2e_kg"] > 0
