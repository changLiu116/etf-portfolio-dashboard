"""Shared latest-quote cache in the existing DynamoDB table."""

from datetime import UTC, datetime
from decimal import Decimal

import boto3

from app.core.markets import canonical_exchange


class QuoteRepository:
    def __init__(self, table_name: str, region_name: str) -> None:
        self._table = boto3.resource("dynamodb", region_name=region_name).Table(table_name)

    @staticmethod
    def _key(symbol: str, exchange: str) -> dict[str, str]:
        return {"PK": f"QUOTE#TWELVE_DATA#{exchange}#{symbol}", "SK": "LATEST"}

    def get(self, symbol: str, exchange: str) -> dict | None:
        result = self._table.get_item(Key=self._key(symbol, exchange), ConsistentRead=True)
        item = result.get("Item")
        if item is None:
            return None
        try:
            price = item["price"]
            timestamp = item["timestamp"]
            fetched_at = datetime.fromisoformat(item["fetched_at"])
            valid = (
                isinstance(item["symbol"], str)
                and isinstance(item["exchange"], str)
                and item["symbol"] == symbol
                and canonical_exchange(item["exchange"].upper()) == canonical_exchange(exchange.upper())
                and item["currency"] == "USD"
                and item["source"] == "twelve_data"
                and isinstance(price, Decimal)
                and price.is_finite()
                and price > 0
                and isinstance(timestamp, (int, Decimal))
                and not isinstance(timestamp, bool)
                and timestamp == int(timestamp)
                and timestamp > 0
                and fetched_at.tzinfo is not None
                and fetched_at <= datetime.now(UTC)
            )
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
            return None
        if not valid:
            return None
        return {key: item[key] for key in ("symbol", "exchange", "currency", "price", "timestamp", "source", "fetched_at")}

    def put(self, symbol: str, exchange: str, quote: dict) -> dict:
        cached = {**quote, "fetched_at": datetime.now(UTC).isoformat()}
        self._table.put_item(Item={**self._key(symbol, exchange), "entity_type": "market_quote", **cached})
        return cached
