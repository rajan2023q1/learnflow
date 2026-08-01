"""UC-1 auth — negative test suite.

Each test traces to a case ID in docs/test-plans/auth-backend-negative-tests.md
(and the relevant AC in docs/UC-1-requirements.md). Failure paths, invalid input,
boundary values, and abuse cases only. Reuses the conftest client/outbox fixtures
and register helpers; JWT-guard cases mint tokens directly like the _mint helper
in test_coverage_edges.py.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import uuid
from datetime import timedelta

import jwt as pyjwt
import pytest
from sqlalchemy import update

from app import database, jwt_service
from app.config import settings
from app.database import utcnow
from app.models import EmailVerificationToken, PasswordResetToken, RefreshToken, User
from app.routers.auth import INVALID_CREDENTIALS, LOCKED_MESSAGE
from tests.conftest import GOOD_PASSWORD, register_and_verify, register_user


# --------------------------------------------------------------------------- #
# Local helpers
# --------------------------------------------------------------------------- #
async def _set_columns(model, **values) -> None:
    """Bulk-update a model's rows (used to age tokens / force lock state)."""
    async with database.SessionLocal() as db:
        await db.execute(update(model).values(**values))
        await db.commit()


def _base_claims(sub: str | None = None, **overrides) -> dict:
    now = int(time.time())
    claims = {
        "sub": sub or str(uuid.uuid4()),
        "email": "x@example.com",
        "roles": ["learner"],
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + 300,
    }
    claims.update(overrides)
    return claims


def _mint_rs256(**overrides) -> str:
    """A well-formed RS256 token signed with the server key; override claims to
    craft the negative variants (wrong iss/aud, expired, missing claim, ...)."""
    private_key, _ = jwt_service._load_keys()
    claims = _base_claims(**overrides)
    for key in ("exp", "iat", "sub"):
        if overrides.get(key) is None and key in overrides:
            claims.pop(key, None)  # allow deliberate omission via key=None
    return pyjwt.encode(claims, private_key, algorithm="RS256")


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# =========================================================================== #
# Registration — input validation & duplicates
# =========================================================================== #
async def test_register_duplicate_email_case_insensitive_returns_409(client):
    # NEG-AUTH-BE-001 (AC-002-01) — same address, different case ⇒ conflict.
    await register_user(client, email="learner@example.com")
    resp = await register_user(client, email="Learner@Example.com")
    assert resp.status_code == 409
    assert resp.json()["detail"] == "An account with this email already exists"


@pytest.mark.parametrize(
    "password",
    [
        "Ab1!x",       # NEG-AUTH-BE-002 — below 8 chars
        "abcdef1!",    # NEG-AUTH-BE-003 — no uppercase
        "Abcdefg!",    # NEG-AUTH-BE-004 — no digit
        "Abcdefg1",    # NEG-AUTH-BE-005 — no special char
    ],
)
async def test_register_weak_password_rejected_422(client, password):
    # NEG-AUTH-BE-002..005 (AC-001-03) — policy enforced at the schema edge.
    resp = await client.post(
        "/auth/register",
        json={"email": "new@example.com", "password": password, "confirm_password": password},
    )
    assert resp.status_code == 422


async def test_register_password_mismatch_rejected_422(client):
    # NEG-AUTH-BE-006 (AC-001-01) — confirm must match.
    resp = await client.post(
        "/auth/register",
        json={"email": "new@example.com", "password": GOOD_PASSWORD, "confirm_password": "Other1!aa"},
    )
    assert resp.status_code == 422


@pytest.mark.parametrize(
    "email",
    ["plainaddress", "a@@b.com", "@b.com", "a b@c.com", ""],
)
async def test_register_malformed_email_rejected_422(client, email):
    # NEG-AUTH-BE-007 (AC-001-01) — EmailStr rejects malformed addresses.
    resp = await client.post(
        "/auth/register",
        json={"email": email, "password": GOOD_PASSWORD, "confirm_password": GOOD_PASSWORD},
    )
    assert resp.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {"email": "new@example.com", "password": GOOD_PASSWORD},          # missing confirm
        {"email": "new@example.com", "confirm_password": GOOD_PASSWORD},  # missing password
        {"password": GOOD_PASSWORD, "confirm_password": GOOD_PASSWORD},   # missing email
    ],
)
async def test_register_missing_required_field_422(client, body):
    # NEG-AUTH-BE-008 — required fields enforced.
    resp = await client.post("/auth/register", json=body)
    assert resp.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {"email": "new@example.com", "password": 12345678, "confirm_password": 12345678},
        {"email": ["a@b.com"], "password": GOOD_PASSWORD, "confirm_password": GOOD_PASSWORD},
    ],
)
async def test_register_wrong_field_type_422(client, body):
    # NEG-AUTH-BE-009 — type coercion must not silently accept bad types.
    resp = await client.post("/auth/register", json=body)
    assert resp.status_code == 422


async def test_register_empty_body_422(client):
    # NEG-AUTH-BE-010 — empty object and non-JSON body ⇒ 422, never 500.
    assert (await client.post("/auth/register", json={})).status_code == 422
    resp = await client.post(
        "/auth/register",
        content="not-json",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 422


async def test_register_password_length_off_by_one(client):
    # NEG-AUTH-BE-011 (AC-001-03) — 7 chars rejected, 8 chars accepted.
    seven = "Ab1!cde"   # 7 chars, otherwise compliant
    eight = "Ab1!cdef"  # 8 chars, compliant
    r7 = await client.post(
        "/auth/register",
        json={"email": "seven@example.com", "password": seven, "confirm_password": seven},
    )
    assert r7.status_code == 422
    r8 = await client.post(
        "/auth/register",
        json={"email": "eight@example.com", "password": eight, "confirm_password": eight},
    )
    assert r8.status_code == 201


async def test_register_oversized_password_handled(client):
    # NEG-AUTH-BE-012 (FR-10) — SHA-256 pre-hash means no bcrypt 72-byte crash.
    big = "Ab1!" + "x" * 5000
    resp = await client.post(
        "/auth/register",
        json={"email": "big@example.com", "password": big, "confirm_password": big},
    )
    assert resp.status_code == 201


async def test_register_response_never_echoes_password(client):
    # NEG-AUTH-BE-013 (AC-002-02) — no password / hash leaks back to the client.
    resp = await register_user(client, email="quiet@example.com")
    assert resp.status_code == 201
    body = resp.json()
    assert set(body.keys()) == {"message", "email_verified"}
    serialized = resp.text.lower()
    assert GOOD_PASSWORD.lower() not in serialized
    assert "hash" not in serialized


# =========================================================================== #
# Email verification (US-003)
# =========================================================================== #
async def test_verify_unknown_token_400(client):
    # NEG-AUTH-BE-020 (AC-003-01) — unknown token rejected.
    resp = await client.post("/auth/verify-email", json={"token": "nope"})
    assert resp.status_code == 400


async def test_verify_expired_token_410_and_deleted(client, outbox):
    # NEG-AUTH-BE-021 (AC-003-02) — expired token ⇒ 410 and consumed.
    await register_user(client, email="exp@example.com")
    token = outbox[-1].token
    await _set_columns(EmailVerificationToken, expires_at=utcnow() - timedelta(hours=1))
    first = await client.post("/auth/verify-email", json={"token": token})
    assert first.status_code == 410
    # Deleted — a second attempt now looks like an unknown token.
    second = await client.post("/auth/verify-email", json={"token": token})
    assert second.status_code == 400


async def test_verify_reused_token_400(client, outbox):
    # NEG-AUTH-BE-022 (AC-003-01) — single-use; replay after success fails.
    await register_user(client, email="reuse@example.com")
    token = outbox[-1].token
    assert (await client.post("/auth/verify-email", json={"token": token})).status_code == 200
    assert (await client.post("/auth/verify-email", json={"token": token})).status_code == 400


async def test_verify_empty_token_400(client):
    # NEG-AUTH-BE-023 — empty string is a lookup miss, not a 500.
    resp = await client.post("/auth/verify-email", json={"token": ""})
    assert resp.status_code == 400


async def test_verify_missing_token_field_422(client):
    # NEG-AUTH-BE-024 — token is required.
    assert (await client.post("/auth/verify-email", json={})).status_code == 422


async def test_resend_unknown_email_uniform_no_send(client, outbox):
    # NEG-AUTH-BE-025 (FR-09) — no account ⇒ 200, nothing sent.
    resp = await client.post("/auth/verify-email/resend", json={"email": "ghost@example.com"})
    assert resp.status_code == 200
    assert outbox == []


async def test_resend_already_verified_uniform_no_send(client, outbox):
    # NEG-AUTH-BE-026 (FR-09) — verified account ⇒ 200, nothing sent.
    await register_and_verify(client, outbox, email="done@example.com")
    outbox.clear()
    resp = await client.post("/auth/verify-email/resend", json={"email": "done@example.com"})
    assert resp.status_code == 200
    assert outbox == []


async def test_resend_endpoint_throttled(client):
    # NEG-AUTH-BE-027 (FR-09) — 6th send from one IP is rejected.
    for _ in range(settings.email_throttle_max):
        r = await client.post("/auth/verify-email/resend", json={"email": "spam@example.com"})
        assert r.status_code == 200
    r = await client.post("/auth/verify-email/resend", json={"email": "spam@example.com"})
    assert r.status_code == 429


# =========================================================================== #
# Login — credentials, verification, enumeration (US-004)
# =========================================================================== #
async def test_login_wrong_password_generic_401(client, outbox):
    # NEG-AUTH-BE-030 (AC-004-02) — generic message on bad password.
    email, _ = await register_and_verify(client, outbox)
    resp = await client.post("/auth/login", json={"email": email, "password": "Wrong1!aa"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == INVALID_CREDENTIALS


async def test_login_unknown_email_indistinguishable_from_wrong_password(client, outbox):
    # NEG-AUTH-BE-031 (AC-004-02, FR-09) — unknown email == wrong password.
    email, _ = await register_and_verify(client, outbox)
    wrong = await client.post("/auth/login", json={"email": email, "password": "Wrong1!aa"})
    unknown = await client.post("/auth/login", json={"email": "ghost@example.com", "password": "Wrong1!aa"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": INVALID_CREDENTIALS}


async def test_login_unverified_email_403(client):
    # NEG-AUTH-BE-032 (AC-004-03) — correct password, unverified ⇒ 403.
    await register_user(client, email="unv@example.com")
    resp = await client.post("/auth/login", json={"email": "unv@example.com", "password": GOOD_PASSWORD})
    assert resp.status_code == 403


async def test_login_malformed_email_422(client):
    # NEG-AUTH-BE-033 — malformed email rejected before credential check.
    resp = await client.post("/auth/login", json={"email": "not-an-email", "password": GOOD_PASSWORD})
    assert resp.status_code == 422


async def test_login_missing_password_422(client):
    # NEG-AUTH-BE-034 — password is required.
    resp = await client.post("/auth/login", json={"email": "a@example.com"})
    assert resp.status_code == 422


async def test_login_invalid_remember_type_422(client, outbox):
    # NEG-AUTH-BE-035 — a non-coercible `remember` value is rejected.
    email, password = await register_and_verify(client, outbox)
    resp = await client.post(
        "/auth/login", json={"email": email, "password": password, "remember": "maybe"}
    )
    assert resp.status_code == 422


async def test_login_empty_password_string_401(client, outbox):
    # NEG-AUTH-BE-036 (AC-004-02) — empty string is allowed by schema, bad creds.
    email, _ = await register_and_verify(client, outbox)
    resp = await client.post("/auth/login", json={"email": email, "password": ""})
    assert resp.status_code == 401


# =========================================================================== #
# Lockout & abuse (US-004 / FR-06)
# =========================================================================== #
async def test_lockout_after_five_failures_sixth_locked_with_email(client, outbox):
    # NEG-AUTH-BE-040 (AC-004-04) — 5 failures stored, 6th (even correct) ⇒ 429 + email.
    email, password = await register_and_verify(client, outbox)
    for _ in range(5):
        r = await client.post("/auth/login", json={"email": email, "password": "Wrong1!aa"})
        assert r.status_code == 401
    r = await client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 429
    assert r.json()["detail"] == LOCKED_MESSAGE
    assert any("locked" in m.subject.lower() for m in outbox)


async def test_login_already_locked_rejects_correct_creds(client, outbox):
    # NEG-AUTH-BE-041 (AC-004-04) — an active lock blocks even correct creds.
    email, password = await register_and_verify(client, outbox)
    await _set_columns(User, locked_until=utcnow() + timedelta(minutes=10))
    resp = await client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 429
    assert resp.json()["detail"] == LOCKED_MESSAGE


async def test_lockout_threshold_does_not_leak_existence(client):
    # NEG-AUTH-BE-042 (FR-09) — unknown email crossing the threshold looks the same.
    for _ in range(5):
        r = await client.post("/auth/login", json={"email": "ghost@example.com", "password": "Wrong1!aa"})
        assert r.status_code == 401
    r = await client.post("/auth/login", json={"email": "ghost@example.com", "password": "Wrong1!aa"})
    assert r.status_code == 429
    assert r.json()["detail"] == LOCKED_MESSAGE


async def test_four_failures_then_correct_still_logs_in(client, outbox):
    # NEG-AUTH-BE-043 (AC-004-04) — off-by-one: 4 failures below the threshold.
    email, password = await register_and_verify(client, outbox)
    for _ in range(4):
        r = await client.post("/auth/login", json={"email": email, "password": "Wrong1!aa"})
        assert r.status_code == 401
    r = await client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200


# =========================================================================== #
# JWT guard on protected route (US-005 / US-007)
# =========================================================================== #
async def test_me_missing_authorization_header_401(client):
    # NEG-AUTH-BE-070 (AC-007-02) — no header ⇒ 401.
    assert (await client.get("/auth/me")).status_code == 401


@pytest.mark.parametrize("header", [{"Authorization": "Bearer "}, {"Authorization": "Basic abc123"}])
async def test_me_malformed_authorization_header_401(client, header):
    # NEG-AUTH-BE-071 (AC-007-02) — empty/non-Bearer scheme ⇒ 401.
    assert (await client.get("/auth/me", headers=header)).status_code == 401


async def test_me_tampered_signature_401(client, outbox):
    # NEG-AUTH-BE-072 (AC-007-02) — mutated token fails signature verification.
    email, password = await register_and_verify(client, outbox)
    login = await client.post("/auth/login", json={"email": email, "password": password})
    token = login.json()["access_token"] + "x"
    assert (await client.get("/auth/me", headers=_auth(token))).status_code == 401


async def test_me_expired_token_401(client):
    # NEG-AUTH-BE-073 (AC-007-02) — exp in the past ⇒ 401.
    past = int(time.time()) - 3600
    token = _mint_rs256(iat=past - 60, exp=past)
    assert (await client.get("/auth/me", headers=_auth(token))).status_code == 401


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


async def test_me_algorithm_confusion_hs256_forged_401(client):
    # NEG-AUTH-BE-074 (AC-007-02, NFR-04) — a hand-crafted HS256 token that HMACs
    # the RS256 *public* key (the classic alg-confusion forgery) must be rejected
    # because the server only accepts RS256. Built manually because PyJWT's encode
    # refuses to use a PEM key as an HMAC secret.
    _, public_key = jwt_service._load_keys()
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url(json.dumps(_base_claims()).encode())
    signing_input = f"{header}.{payload}".encode("ascii")
    signature = hmac.new(public_key.encode("ascii"), signing_input, hashlib.sha256).digest()
    forged = f"{header}.{payload}.{_b64url(signature)}"
    assert (await client.get("/auth/me", headers=_auth(forged))).status_code == 401


async def test_me_alg_none_unsigned_token_401(client):
    # NEG-AUTH-BE-075 (AC-007-02) — unsigned "none" token rejected.
    unsigned = pyjwt.encode(_base_claims(), key=None, algorithm="none")
    assert (await client.get("/auth/me", headers=_auth(unsigned))).status_code == 401


async def test_me_wrong_issuer_401(client):
    # NEG-AUTH-BE-076 (AC-007-02) — issuer mismatch ⇒ 401.
    token = _mint_rs256(iss="evil-issuer")
    assert (await client.get("/auth/me", headers=_auth(token))).status_code == 401


async def test_me_wrong_audience_401(client):
    # NEG-AUTH-BE-077 (AC-007-02) — audience mismatch ⇒ 401.
    token = _mint_rs256(aud="some-other-api")
    assert (await client.get("/auth/me", headers=_auth(token))).status_code == 401


@pytest.mark.parametrize("missing", ["exp", "iat", "sub"])
async def test_me_missing_required_claim_401(client, missing):
    # NEG-AUTH-BE-078 (AC-007-02) — a required claim omitted ⇒ 401.
    private_key, _ = jwt_service._load_keys()
    claims = _base_claims()
    claims.pop(missing)
    token = pyjwt.encode(claims, private_key, algorithm="RS256")
    assert (await client.get("/auth/me", headers=_auth(token))).status_code == 401


async def test_me_non_uuid_sub_401(client):
    # NEG-AUTH-BE-079 (AC-007-02) — sub that is not a UUID ⇒ 401.
    token = _mint_rs256(sub="not-a-uuid")
    assert (await client.get("/auth/me", headers=_auth(token))).status_code == 401


async def test_me_valid_signature_unknown_user_401(client):
    # NEG-AUTH-BE-080 (AC-007-02) — signed for a non-existent user ⇒ 401.
    token = _mint_rs256(sub=str(uuid.uuid4()))
    assert (await client.get("/auth/me", headers=_auth(token))).status_code == 401


# =========================================================================== #
# Refresh rotation & reuse detection (US-008)
# =========================================================================== #
async def test_refresh_missing_cookie_401(client):
    # NEG-AUTH-BE-060 (AC-008-01) — no cookie ⇒ 401.
    resp = await client.post("/auth/refresh")
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Missing refresh token"


async def test_refresh_unknown_cookie_401_clears_cookie(client):
    # NEG-AUTH-BE-061 (AC-008-01) — unknown token ⇒ 401 and the cookie is cleared.
    #
    # DEFECT (expected-to-fail): the endpoint calls _clear_refresh_cookie(response)
    # and then raises HTTPException. FastAPI discards the injected Response's
    # Set-Cookie on the raise path, so the documented "clear the cookie" behaviour
    # never reaches the client (verified: no Set-Cookie header on the 401). This
    # assertion pins the *correct* intended behaviour and fails loudly until the
    # product clears the cookie via the error response (e.g. a custom exception
    # handler or returning a JSONResponse with the deletion header). Do NOT weaken.
    resp = await client.post("/auth/refresh", cookies={"lf_refresh": "bogus-value"})
    assert resp.status_code == 401
    set_cookie = " ".join(resp.headers.get_list("set-cookie")).lower()
    assert "lf_refresh=" in set_cookie  # a deletion Set-Cookie was emitted


async def test_refresh_reuse_revokes_family_and_alerts(client, outbox):
    # NEG-AUTH-BE-062 (AC-008-02) — replaying a rotated token kills the family.
    email, password = await register_and_verify(client, outbox)
    await client.post("/auth/login", json={"email": email, "password": password})
    stolen = client.cookies.get("lf_refresh")
    await client.post("/auth/refresh")  # rotate — `stolen` now revoked

    resp = await client.post("/auth/refresh", cookies={"lf_refresh": stolen})
    assert resp.status_code == 401
    assert any("security" in m.subject.lower() for m in outbox)
    # The current (rotated) token is now dead too — whole family revoked.
    assert (await client.post("/auth/refresh")).status_code == 401


async def test_refresh_expired_token_401(client, outbox):
    # NEG-AUTH-BE-063 (FR-04) — expired refresh token ⇒ 401.
    email, password = await register_and_verify(client, outbox)
    await client.post("/auth/login", json={"email": email, "password": password})
    await _set_columns(RefreshToken, expires_at=utcnow() - timedelta(days=1))
    assert (await client.post("/auth/refresh")).status_code == 401


async def test_refresh_after_logout_401(client, outbox):
    # NEG-AUTH-BE-064 (AC-006-01) — logout revokes the token, refresh then 401.
    email, password = await register_and_verify(client, outbox)
    await client.post("/auth/login", json={"email": email, "password": password})
    assert (await client.post("/auth/logout")).status_code == 200
    assert (await client.post("/auth/refresh")).status_code == 401


# =========================================================================== #
# Logout (US-006)
# =========================================================================== #
async def test_logout_without_cookie_is_idempotent(client):
    # NEG-AUTH-BE-085 (AC-006-01) — logout never errors even with no session.
    assert (await client.post("/auth/logout")).status_code == 200


async def test_double_logout_stays_200_and_token_dead(client, outbox):
    # NEG-AUTH-BE-086 (AC-006-01) — repeat logout is safe; token stays revoked.
    email, password = await register_and_verify(client, outbox)
    await client.post("/auth/login", json={"email": email, "password": password})
    assert (await client.post("/auth/logout")).status_code == 200
    assert (await client.post("/auth/logout")).status_code == 200
    assert (await client.post("/auth/refresh")).status_code == 401


# =========================================================================== #
# Password reset (US-009/010/011)
# =========================================================================== #
async def test_reset_request_unknown_email_uniform_200_no_send(client, outbox):
    # NEG-AUTH-BE-050 (AC-009-01, FR-09) — unknown email ⇒ 200, nothing sent.
    resp = await client.post("/auth/password-reset/request", json={"email": "ghost@example.com"})
    assert resp.status_code == 200
    assert outbox == []


async def test_reset_request_throttled(client):
    # NEG-AUTH-BE-051 (FR-09) — 6th request from one IP is rejected.
    for _ in range(settings.email_throttle_max):
        r = await client.post("/auth/password-reset/request", json={"email": "x@example.com"})
        assert r.status_code == 200
    r = await client.post("/auth/password-reset/request", json={"email": "x@example.com"})
    assert r.status_code == 429


async def test_reset_confirm_unknown_token_400(client):
    # NEG-AUTH-BE-052 (AC-010-01) — unknown token ⇒ 400.
    resp = await client.post(
        "/auth/password-reset/confirm",
        json={"token": "bogus", "password": "Brand0New!pw", "confirm_password": "Brand0New!pw"},
    )
    assert resp.status_code == 400


async def test_reset_confirm_expired_token_410_and_deleted(client, outbox):
    # NEG-AUTH-BE-053 (AC-011-01) — expired token ⇒ 410 and consumed.
    email, _ = await register_and_verify(client, outbox)
    await client.post("/auth/password-reset/request", json={"email": email})
    token = outbox[-1].token
    await _set_columns(PasswordResetToken, expires_at=utcnow() - timedelta(hours=2))
    new = "Brand0New!pw"
    first = await client.post(
        "/auth/password-reset/confirm",
        json={"token": token, "password": new, "confirm_password": new},
    )
    assert first.status_code == 410
    # Deleted — replay now looks unknown.
    second = await client.post(
        "/auth/password-reset/confirm",
        json={"token": token, "password": new, "confirm_password": new},
    )
    assert second.status_code == 400


async def test_reset_confirm_reused_token_400(client, outbox):
    # NEG-AUTH-BE-054 (AC-010-01) — single-use; replay after success ⇒ 400.
    email, _ = await register_and_verify(client, outbox)
    await client.post("/auth/password-reset/request", json={"email": email})
    token = outbox[-1].token
    new = "Brand0New!pw"
    first = await client.post(
        "/auth/password-reset/confirm",
        json={"token": token, "password": new, "confirm_password": new},
    )
    assert first.status_code == 200
    second = await client.post(
        "/auth/password-reset/confirm",
        json={"token": token, "password": new, "confirm_password": new},
    )
    assert second.status_code == 400


async def test_reset_confirm_password_mismatch_422(client):
    # NEG-AUTH-BE-055 (AC-010-01) — password/confirm mismatch ⇒ 422.
    resp = await client.post(
        "/auth/password-reset/confirm",
        json={"token": "x", "password": GOOD_PASSWORD, "confirm_password": "Other1!aa"},
    )
    assert resp.status_code == 422


async def test_reset_confirm_weak_password_422(client, outbox):
    # NEG-AUTH-BE-056 (AC-010-01) — weak new password rejected before token use.
    email, _ = await register_and_verify(client, outbox)
    await client.post("/auth/password-reset/request", json={"email": email})
    token = outbox[-1].token
    resp = await client.post(
        "/auth/password-reset/confirm",
        json={"token": token, "password": "weak", "confirm_password": "weak"},
    )
    assert resp.status_code == 422


async def test_reset_confirm_revokes_existing_sessions(client, outbox):
    # NEG-AUTH-BE-057 (AC-010-02, FR-08) — completing reset kills active sessions.
    email, password = await register_and_verify(client, outbox)
    await client.post("/auth/login", json={"email": email, "password": password})
    await client.post("/auth/password-reset/request", json={"email": email})
    token = outbox[-1].token
    new = "Brand0New!pw"
    resp = await client.post(
        "/auth/password-reset/confirm",
        json={"token": token, "password": new, "confirm_password": new},
    )
    assert resp.status_code == 200
    # The pre-reset refresh token no longer works.
    assert (await client.post("/auth/refresh")).status_code == 401


@pytest.mark.parametrize(
    "body",
    [
        {"password": GOOD_PASSWORD, "confirm_password": GOOD_PASSWORD},  # missing token
        {"token": "x", "confirm_password": GOOD_PASSWORD},               # missing password
        {"token": "x", "password": GOOD_PASSWORD},                       # missing confirm
    ],
)
async def test_reset_confirm_missing_fields_422(client, body):
    # NEG-AUTH-BE-058 — required fields enforced.
    assert (await client.post("/auth/password-reset/confirm", json=body)).status_code == 422
