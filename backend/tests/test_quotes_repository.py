"""Check quote items fit the existing PK/SK DynamoDB table."""

from decimal import Decimal
from unittest.mock import Mock, patch

from boto3.dynamodb.types import TypeSerializer

from app.repositories.quotes import QuoteRepository


def test_quote_item_uses_distinct_keys_and_dynamodb_numbers() -> None:
    table = Mock()
    resource = Mock()
    resource.Table.return_value = table
    with patch("app.repositories.quotes.boto3.resource", return_value=resource):
        repository = QuoteRepository("test-table", "us-east-2")

    quote = {
        "symbol": "VTI", "exchange": "NYSE ARCA", "currency": "USD",
        "price": Decimal("312.45"), "timestamp": 1760000000,
        "source": "twelve_data",
    }
    repository.put("VTI", "NYSE ARCA", quote)

    item = table.put_item.call_args.kwargs["Item"]
    assert item["PK"] == "QUOTE#TWELVE_DATA#NYSE ARCA#VTI"
    assert item["SK"] == "LATEST"
    assert item["entity_type"] == "market_quote"
    assert item["price"] == Decimal("312.45")
    assert isinstance(item["fetched_at"], str)
    serialized = {key: TypeSerializer().serialize(value) for key, value in item.items()}
    assert serialized["price"] == {"N": "312.45"}
    assert serialized["timestamp"] == {"N": "1760000000"}

    table.get_item.return_value = {"Item": item}
    cached = repository.get("VTI", "NYSE ARCA")
    assert table.get_item.call_args.kwargs["Key"] == {
        "PK": "QUOTE#TWELVE_DATA#NYSE ARCA#VTI", "SK": "LATEST",
    }
    assert cached == {**quote, "fetched_at": item["fetched_at"]}


def test_malformed_cached_quote_is_a_cache_miss() -> None:
    table = Mock()
    resource = Mock()
    resource.Table.return_value = table
    with patch("app.repositories.quotes.boto3.resource", return_value=resource):
        repository = QuoteRepository("test-table", "us-east-2")

    valid = {
        "symbol": "VTI", "exchange": "NYSE", "currency": "USD",
        "price": Decimal("312.45"), "timestamp": Decimal("1760000000"),
        "source": "twelve_data", "fetched_at": "2025-10-09T00:00:00+00:00",
    }
    table.get_item.return_value = {"Item": valid}
    assert repository.get("VTI", "NYSE") == valid
    assert repository.get("VTI", "NYSE ARCA") is None

    for change in (
        {"fetched_at": "invalid"}, {"fetched_at": "2025-10-09T00:00:00"},
        {"price": Decimal("NaN")}, {"price": Decimal("-1")},
        {"symbol": "VOO"}, {"exchange": "NASDAQ"}, {"exchange": 123},
        {"currency": "CAD"},
        {"timestamp": Decimal("1.5")}, {"source": "other"},
    ):
        table.get_item.return_value = {"Item": {**valid, **change}}
        assert repository.get("VTI", "NYSE") is None
    table.get_item.return_value = {"Item": {"symbol": "VTI"}}
    assert repository.get("VTI", "NYSE") is None
