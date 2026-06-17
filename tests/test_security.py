"""Security control tests (Medium Impact — must be visible and verified)."""


def test_security_headers_present_on_health(client):
    r = client.get("/health")
    h = r.headers
    assert h["X-Content-Type-Options"] == "nosniff"
    assert h["X-Frame-Options"] == "DENY"
    assert h["X-XSS-Protection"] == "1; mode=block"
    assert h["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "max-age=31536000" in h["Strict-Transport-Security"]


def test_anonymous_cookie_is_httponly(client):
    r = client.get("/health")
    set_cookie = r.headers.get("set-cookie", "")
    assert "ecotrack_uid" in set_cookie
    assert "HttpOnly" in set_cookie


def test_cors_credentials_disabled(client):
    # allow_credentials=False means no Access-Control-Allow-Credentials header.
    r = client.get("/health", headers={"Origin": "https://evil.example"})
    assert r.headers.get("Access-Control-Allow-Credentials") != "true"


def test_rate_limit_does_not_break_normal_use(client):
    # A handful of writes well under the 60/min limit must all succeed.
    for _ in range(5):
        r = client.post(
            "/entries",
            json={"category": "waste", "subtype": "landfill_kg", "amount": 1},
        )
        assert r.status_code == 200
