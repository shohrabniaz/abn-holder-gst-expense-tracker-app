from __future__ import annotations

VALID_ABN = "51824753556"  # ATO sample ABN, passes the modulus-89 checksum.


def register_demo(client, email="trader@example.com", password="supersecret"):
    resp = client.post(
        "/api/register",
        json={"email": email, "password": password, "abn": VALID_ABN},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()
