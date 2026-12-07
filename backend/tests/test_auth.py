"""Owner and visitor identities stay separate."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from fastapi import HTTPException

from app.api.holdings import get_holding_repository, get_holding_quote_service
from app.core.config import Settings, get_settings
from app.main import app
from app.core.auth import Principal


SETTINGS = Settings(
    "us-east-2", "test-table", "default", None,
    environment="np", cognito_user_pool_id="us-east-2_test",
    cognito_app_client_id="np-client", cognito_allowed_sub="owner-sub",
)
ISSUER = "https://cognito-idp.us-east-2.amazonaws.com/us-east-2_test"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(sub: str, **changes: object) -> str:
    claims = {
        "iss": ISSUER,
        "sub": sub,
        "client_id": "np-client",
        "token_use": "access",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    claims.update(changes)
    return jwt.encode(claims, KEY, algorithm="RS256", headers={"kid": "test"})


def test_np_requires_valid_token_and_keeps_visitor_identity() -> None:
    app.dependency_overrides[get_settings] = lambda: SETTINGS
    class Repo:
        def has_duplicate(self, _holding):
            return False
        def create(self, _holding):
            return {"holding_id": "48f90c85-494f-4f44-ac69-ad41bd7cb258", "ticker": "VOO", "exchange": "NYSE", "currency": "USD", "instrument_type": "ETF", "created_at": "2026-12-06T00:00:00Z", "updated_at": "2026-12-06T00:00:00Z"}
    class Quotes:
        def find_instrument_type(self, _holding, _visitor_sub=None):
            return "ETF"
    app.dependency_overrides[get_holding_repository] = lambda: Repo()
    app.dependency_overrides[get_holding_quote_service] = lambda: Quotes()
    with patch("app.core.auth._jwks_client", return_value=SimpleNamespace(get_signing_key_from_jwt=lambda _: SimpleNamespace(key=KEY.public_key()))):
        try:
            with TestClient(app) as client:
                assert client.get("/me").status_code == 401
                assert client.get("/me", headers={"Authorization": f"Bearer {token('owner-sub')}"}).json() == {"role": "owner"}
                visitor = {"Authorization": f"Bearer {token('visitor-sub')}"}
                assert client.get("/me", headers=visitor).json() == {"role": "visitor"}
                assert client.post("/holdings", headers=visitor, json={"ticker": "VOO", "exchange": "NYSE", "currency": "USD"}).status_code == 201
                assert client.get("/me", headers={"Authorization": f"Bearer {token('visitor-sub', client_id='wrong')}"}).status_code == 401
                assert client.get("/me", headers={"Authorization": f"Bearer {token('')}"}).status_code == 401
                assert client.get("/me", headers={"Authorization": f"Bearer {token('visitor-sub', exp=datetime.now(timezone.utc) - timedelta(seconds=1))}"}).status_code == 401
        finally:
            app.dependency_overrides.clear()


def test_holdings_repository_rejects_another_accounts_portfolio() -> None:
    class Portfolios:
        def owns(self, principal: Principal, portfolio_id: str) -> bool:
            return (principal.sub == "visitor-a" and portfolio_id == "portfolio-a") or (principal.sub == "owner-sub" and portfolio_id in {"default", "owner-created"})
    with patch("app.api.holdings.HoldingRepository") as holding_repository:
        try:
            get_holding_repository(SETTINGS, Principal("visitor-b", "visitor"), Portfolios(), "portfolio-a")
        except HTTPException as exc:
            assert exc.status_code == 404
        else:
            raise AssertionError("Cross-account portfolio access must be rejected")
        holding_repository.assert_not_called()
        get_holding_repository(SETTINGS, Principal("visitor-a", "visitor"), Portfolios(), "portfolio-a")
        assert holding_repository.call_args.kwargs["holding_limit"] == 20
        assert holding_repository.call_args.kwargs["owner_sub"] == "visitor-a"
        get_holding_repository(SETTINGS, Principal("owner-sub", "owner"), Portfolios(), "default")
        assert holding_repository.call_args.kwargs["track_count"] is False
        get_holding_repository(SETTINGS, Principal("owner-sub", "owner"), Portfolios(), "owner-created")
        assert holding_repository.call_args.kwargs["track_count"] is True
