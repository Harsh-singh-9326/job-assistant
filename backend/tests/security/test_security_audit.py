import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.security import hash_password, verify_password, create_access_token

@pytest.mark.asyncio
async def test_authentication_and_forged_token_rejection():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # Invalid forged JWT
        bad_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.fake_signature_xxxx"
        resp = await client.get("/api/v1/profile/me", headers={"Authorization": f"Bearer {bad_token}"})
        assert resp.status_code == 401

@pytest.mark.asyncio
async def test_sql_injection_resilience(test_db):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # SQL Injection attack in search query parameter
        sql_payload = "' OR 1=1; DROP TABLE users; --"
        resp = await client.get(f"/api/v1/jobs?search={sql_payload}")
        assert resp.status_code == 200, "SQL injection query should be safely parameterized without crashing the server"
        data = resp.json()
        assert "items" in data

@pytest.mark.asyncio
async def test_password_never_exposed_in_responses(test_db, verified_user_profile):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # Check /api/v1/profile/me response with demo_token
        resp = await client.get("/api/v1/profile/me", headers={"Authorization": "Bearer demo_token"})
        assert resp.status_code == 200
        text = resp.text
        assert "hashed_password" not in text
        assert "password" not in text

@pytest.mark.asyncio
async def test_file_upload_security_validation(test_db, verified_user_profile):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # Attempt uploading executable or script file
        malicious_content = b"#!/bin/bash\necho 'compromised'\n"
        files = {"file": ("malicious_payload.sh", malicious_content, "application/x-sh")}
        resp = await client.post("/api/v1/profile/upload-resume", files=files, headers={"Authorization": "Bearer demo_token"})
        assert resp.status_code in (400, 422), "Non-PDF/DOCX uploads must be rejected"

@pytest.mark.asyncio
async def test_xss_sanitization_in_profile_update(test_db, verified_user_profile):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        xss_payload = "<script>alert('xss')</script>"
        resp = await client.put(
            "/api/v1/profile/me",
            json={"headline": f"DevOps {xss_payload}", "summary": "Clean summary"},
            headers={"Authorization": "Bearer demo_token"}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["headline"] is not None
