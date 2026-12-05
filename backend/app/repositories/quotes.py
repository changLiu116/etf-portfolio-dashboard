"""Shared latest-quote cache in the existing DynamoDB table."""

from datetime import UTC, datetime

import boto3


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
        return {key: item[key] for key in ("symbol", "exchange", "currency", "price", "timestamp", "source", "fetched_at")}

    def put(self, symbol: str, exchange: str, quote: dict) -> dict:
        cached = {**quote, "fetched_at": datetime.now(UTC).isoformat()}
        self._table.put_item(Item={**self._key(symbol, exchange), "entity_type": "market_quote", **cached})
        return cached
