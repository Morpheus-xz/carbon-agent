"""Tests for /goals (REDUCE)."""


def test_set_goal_then_get_goal_returns_progress(client):
    client.post(
        "/entries",
        json={"category": "transport", "subtype": "car_petrol_km", "amount": 100},
    )  # 19.2 kg
    client.post("/goals", json={"target_kg_co2e_per_month": 100})
    r = client.get("/goals")
    assert r.status_code == 200
    body = r.json()
    assert body["target_kg_co2e_per_month"] == 100
    assert body["current_month_kg_co2e"] == 19.2
    assert body["on_track"] is True
    assert body["progress_pct"] == 19.2


def test_get_goal_no_goal_set_returns_none(client):
    r = client.get("/goals")
    assert r.status_code == 200
    assert r.json() is None
