"""Endpoint + validation tests for /entries (TRACK)."""


def _entry(category="transport", subtype="car_petrol_km", amount=10, note=None):
    return {"category": category, "subtype": subtype, "amount": amount, "note": note}


def test_add_entry_valid_returns_200_with_co2e(client):
    r = client.post("/entries", json=_entry(amount=100))
    assert r.status_code == 200
    body = r.json()
    assert body["co2e_kg"] == 19.2
    assert "id" in body and body["category"] == "transport"


def test_add_entry_negative_amount_rejected_422(client):
    r = client.post("/entries", json=_entry(amount=-5))
    assert r.status_code == 422


def test_add_entry_unknown_subtype_rejected_422(client):
    r = client.post("/entries", json=_entry(subtype="rocket_km"))
    assert r.status_code == 422


def test_add_entry_amount_over_max_rejected_422(client):
    r = client.post("/entries", json=_entry(amount=10_000_000))
    assert r.status_code == 422


def test_list_entries_empty_for_new_user(client):
    r = client.get("/entries")
    assert r.status_code == 200
    assert r.json() == []


def test_list_entries_returns_added_entry(client):
    client.post("/entries", json=_entry(amount=20))
    r = client.get("/entries")
    assert len(r.json()) == 1


def test_delete_entry_existing_returns_200(client):
    created = client.post("/entries", json=_entry()).json()
    r = client.delete(f"/entries/{created['id']}")
    assert r.status_code == 200
    assert r.json() == {"deleted": True}


def test_delete_entry_nonexistent_returns_404(client):
    r = client.delete("/entries/does-not-exist")
    assert r.status_code == 404
