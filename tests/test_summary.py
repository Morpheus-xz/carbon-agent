"""Tests for /summary aggregation (TRACK)."""


def _post(client, category, subtype, amount):
    return client.post(
        "/entries",
        json={"category": category, "subtype": subtype, "amount": amount},
    )


def test_summary_no_entries_returns_zero_total(client):
    r = client.get("/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["total_co2e_kg"] == 0.0
    assert body["top_category"] is None
    assert body["vs_global_avg_pct"] is None


def test_summary_aggregates_correctly_across_categories(client):
    _post(client, "transport", "car_petrol_km", 100)  # 19.2
    _post(client, "food", "diet_vegan_day", 1)         # 2.89
    r = client.get("/summary").json()
    assert r["by_category"]["transport"] == 19.2
    assert r["by_category"]["food"] == 2.89
    assert r["total_co2e_kg"] == round(19.2 + 2.89, 2)


def test_summary_top_category_is_highest_emitter(client):
    _post(client, "transport", "car_petrol_km", 100)  # 19.2
    _post(client, "waste", "landfill_kg", 1)           # 0.58
    r = client.get("/summary").json()
    assert r["top_category"] == "transport"
