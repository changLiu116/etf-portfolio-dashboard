"""Environment-based application configuration."""

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    """Configuration values used by the API."""

    aws_region: str
    dynamodb_table_name: str
    portfolio_id: str
    twelve_data_api_key: str | None
    environment: str = "local"
    cognito_user_pool_id: str | None = None
    cognito_app_client_id: str | None = None
    cognito_allowed_sub: str | None = None


@lru_cache
def get_settings() -> Settings:
    """Read settings once per application process."""
    return Settings(
        aws_region=os.getenv("AWS_REGION", "us-east-2"),
        dynamodb_table_name=os.getenv(
            "DYNAMODB_TABLE_NAME",
            "etf-portfolio-dashboard-dev",
        ),
        portfolio_id=os.getenv("PORTFOLIO_ID", "default"),
        twelve_data_api_key=os.getenv("TWELVE_DATA_API_KEY"),
        environment=os.getenv("APP_ENV", "np"),
        cognito_user_pool_id=os.getenv("COGNITO_USER_POOL_ID"),
        cognito_app_client_id=os.getenv("COGNITO_APP_CLIENT_ID"),
        cognito_allowed_sub=os.getenv("COGNITO_ALLOWED_SUB"),
    )

