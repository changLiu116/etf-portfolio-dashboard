"""AWS Lambda entry point for the existing FastAPI application."""

import json
import os
from functools import lru_cache

import boto3
from mangum import Mangum

from app.main import app


@lru_cache(maxsize=1)
def _load_twelve_data_key(secret_id: str) -> str:
    response = boto3.client("secretsmanager", region_name=os.environ.get("AWS_REGION", "us-east-2")).get_secret_value(SecretId=secret_id)
    value = json.loads(response["SecretString"])
    key = value.get("twelve_data_api_key")
    if not isinstance(key, str) or not key:
        raise RuntimeError("Twelve Data secret has no twelve_data_api_key")
    return key


_asgi_handler = Mangum(app, lifespan="off")


def handler(event: dict, context: object) -> dict:
    """Inject the np key at runtime before FastAPI reads process settings."""
    secret_id = os.environ.get("TWELVE_DATA_SECRET_ID")
    if secret_id and not os.environ.get("TWELVE_DATA_API_KEY"):
        os.environ["TWELVE_DATA_API_KEY"] = _load_twelve_data_key(secret_id)
    return _asgi_handler(event, context)
