"""Exercise the API, holding query, quote cache, and provider adapter together."""

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.api.holdings import get_holding_quote_service
from app.api.portfolios import get_portfolio_repository
from app.core.config import Settings, get_settings
from app.main import app


def test_holdings_refresh_then_reuse_quote_without_second_provider_call() -> None:
    now = datetime.now(UTC).isoformat()
    holding_item = {
        "PK": "PORTFOLIO#default", "SK": "HOLDING#test-id",
        "entity_type": "holding", "holding_id": "test-id",
        "ticker": "VTI", "exchange": "NYSE ARCA", "currency": "USD",
        "created_at": now, "updated_at": now,
    }
    cache: dict[tuple[str, str], dict] = {}
    table = Mock()
    table.query.return_value = {"Items": [holding_item]}
    table.get_item.side_effect = lambda Key, **kwargs: {"Item": cache[Key["PK"], Key["SK"]]} if (Key["PK"], Key["SK"]) in cache else {}
    table.put_item.side_effect = lambda Item: cache.__setitem__((Item["PK"], Item["SK"]), Item)
    resource = Mock()
    resource.Table.return_value = table

    quote = {
        "symbol": "VTI", "exchange": "NYSE ARCA", "currency": "USD",
        "price": Decimal("312.45"), "timestamp": 1760000000,
        "source": "twelve_data",
    }
    settings = Settings("us-east-2", "test-table", "default", "test-key")
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_portfolio_repository] = lambda: Mock(owns=lambda _principal, _id: True)
    get_holding_quote_service.cache_clear()
    try:
        with patch("app.repositories.holdings.boto3.resource", return_value=resource), patch(
            "app.repositories.quotes.boto3.resource", return_value=resource
        ), patch("app.services.twelve_data.TwelveDataClient.quote", return_value=quote) as provider:
            client = TestClient(app)
            first = client.get("/holdings")
            second = client.get("/holdings")
    finally:
        app.dependency_overrides.clear()
        get_holding_quote_service.cache_clear()

    assert first.status_code == second.status_code == 200
    assert first.json()[0]["quote_status"] == "refreshed"
    assert second.json()[0]["quote_status"] == "cached"
    assert second.json()[0]["market_quote"]["price"] == "312.45"
    assert cache["QUOTE#TWELVE_DATA#NYSE ARCA#VTI", "LATEST"]["entity_type"] == "market_quote"
    provider.assert_called_once_with("VTI", "NYSE ARCA")
