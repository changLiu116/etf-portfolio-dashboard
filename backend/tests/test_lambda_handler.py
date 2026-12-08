"""Lambda entry point uses the np secret without embedding it in the image."""

import json
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from app import lambda_handler
from app.core.auth import _jwks_client
from app.core.config import get_settings


def http_event(path: str, authorization: str | None = None) -> dict:
    headers = {"host": "example.execute-api.us-east-2.amazonaws.com"}
    if authorization is not None:
        headers["authorization"] = authorization
    return {
        "version": "2.0", "routeKey": "$default", "rawPath": path,
        "rawQueryString": "", "headers": headers,
        "requestContext": {"http": {"method": "GET", "path": path, "sourceIp": "127.0.0.1", "userAgent": "test"}, "stage": "$default"},
        "isBase64Encoded": False,
    }


def test_http_api_v2_event_reaches_fastapi_health() -> None:
    with patch.dict(os.environ, {"APP_ENV": "local"}):
        response = lambda_handler.handler(http_event("/health"), None)
    assert response["statusCode"] == 200
    assert json.loads(response["body"]) == {"status": "ok"}


def test_http_api_v2_event_checks_cognito_access_tokens() -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    issuer = "https://cognito-idp.us-east-2.amazonaws.com/us-east-2_test"

    def signed_token(sub: str, **changes: object) -> str:
        claims = {
            "iss": issuer, "sub": sub, "client_id": "np-client", "token_use": "access",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        }
        claims.update(changes)
        return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test"})

    np_environment = {
        "APP_ENV": "np", "AWS_REGION": "us-east-2",
        "COGNITO_USER_POOL_ID": "us-east-2_test",
        "COGNITO_APP_CLIENT_ID": "np-client",
        "COGNITO_ALLOWED_SUB": "owner-sub",
    }
    jwks = SimpleNamespace(get_signing_key_from_jwt=lambda _: SimpleNamespace(key=key.public_key()))
    with patch.dict(os.environ, np_environment), patch("app.core.auth._jwks_client", return_value=jwks):
        get_settings.cache_clear()
        try:
            invoke = lambda auth=None: lambda_handler.handler(http_event("/me", auth), None)
            assert invoke()["statusCode"] == 401
            assert json.loads(invoke(f"Bearer {signed_token('owner-sub')}")["body"]) == {"role": "owner"}
            assert json.loads(invoke(f"Bearer {signed_token('visitor-sub')}")["body"]) == {"role": "visitor"}
            assert invoke(f"Bearer {signed_token('visitor-sub', client_id='wrong')}")["statusCode"] == 401
            assert invoke(f"Bearer {signed_token('visitor-sub', token_use='id')}")["statusCode"] == 401
            assert invoke(f"Bearer {signed_token('visitor-sub', iss='https://example.invalid')}")["statusCode"] == 401
            assert invoke(f"Bearer {signed_token('visitor-sub', exp=datetime.now(timezone.utc) - timedelta(seconds=1))}")["statusCode"] == 401
            other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            invalid_signature = jwt.encode({
                "iss": issuer, "sub": "visitor-sub", "client_id": "np-client",
                "token_use": "access", "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            }, other_key, algorithm="RS256", headers={"kid": "test"})
            assert invoke(f"Bearer {invalid_signature}")["statusCode"] == 401
            assert invoke("Bearer malformed-token")["statusCode"] == 401
        finally:
            get_settings.cache_clear()


def test_loads_named_key_from_secrets_manager() -> None:
    client = Mock()
    client.get_secret_value.return_value = {"SecretString": json.dumps({"twelve_data_api_key": "test-value"})}
    lambda_handler._load_twelve_data_key.cache_clear()
    with patch("app.lambda_handler.boto3.client", return_value=client):
        assert lambda_handler._load_twelve_data_key("example-secret") == "test-value"
    client.get_secret_value.assert_called_once_with(SecretId="example-secret")


def test_handler_sets_stable_environment_name_before_invocation() -> None:
    event = {"version": "2.0", "rawPath": "/health"}
    with patch.dict("os.environ", {"TWELVE_DATA_SECRET_ID": "example-secret"}, clear=False), \
         patch("app.lambda_handler._load_twelve_data_key", return_value="test-value"), \
         patch("app.lambda_handler._asgi_handler", return_value={"statusCode": 200}) as invoke:
        os_env = os.environ
        old = os_env.pop("TWELVE_DATA_API_KEY", None)
        try:
            assert lambda_handler.handler(event, object()) == {"statusCode": 200}
            assert os_env["TWELVE_DATA_API_KEY"] == "test-value"
            invoke.assert_called_once()
        finally:
            os_env.pop("TWELVE_DATA_API_KEY", None)
            if old is not None:
                os_env["TWELVE_DATA_API_KEY"] = old


def test_np_lambda_uses_mocked_secrets_manager_and_cognito_jwks() -> None:
    """Exercise the actual Lambda adapter and JWT verifier across AWS boundaries."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwk["kid"] = "np-test-key"
    issuer = "https://cognito-idp.us-east-2.amazonaws.com/us-east-2_test"
    secret = Mock()
    secret.get_secret_value.return_value = {"SecretString": json.dumps({"twelve_data_api_key": "mocked-key"})}
    np_environment = {
        "APP_ENV": "np", "AWS_REGION": "us-east-2",
        "DYNAMODB_TABLE_NAME": "mock-np-table",
        "COGNITO_USER_POOL_ID": "us-east-2_test",
        "COGNITO_APP_CLIENT_ID": "np-client",
        "COGNITO_ALLOWED_SUB": "owner-sub",
        "TWELVE_DATA_SECRET_ID": "mock-secret-id",
    }

    def token(sub: str) -> str:
        return jwt.encode({
            "iss": issuer, "sub": sub, "client_id": "np-client", "token_use": "access",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        }, key, algorithm="RS256", headers={"kid": "np-test-key"})

    with patch.dict(os.environ, np_environment, clear=True), \
         patch("app.lambda_handler.boto3.client", return_value=secret) as secrets_client, \
         patch("jwt.jwks_client.PyJWKClient.fetch_data", return_value={"keys": [jwk]}) as fetch_jwks:
        get_settings.cache_clear()
        _jwks_client.cache_clear()
        lambda_handler._load_twelve_data_key.cache_clear()
        try:
            assert lambda_handler.handler(http_event("/me"), None)["statusCode"] == 401
            owner = lambda_handler.handler(http_event("/me", f"Bearer {token('owner-sub')}"), None)
            visitor = lambda_handler.handler(http_event("/me", f"Bearer {token('visitor-sub')}"), None)
            assert json.loads(owner["body"]) == {"role": "owner"}
            assert json.loads(visitor["body"]) == {"role": "visitor"}
            assert os.environ["TWELVE_DATA_API_KEY"] == "mocked-key"
            secrets_client.assert_called_once_with("secretsmanager", region_name="us-east-2")
            secret.get_secret_value.assert_called_once_with(SecretId="mock-secret-id")
            fetch_jwks.assert_called_once()
        finally:
            get_settings.cache_clear()
            _jwks_client.cache_clear()
            lambda_handler._load_twelve_data_key.cache_clear()
