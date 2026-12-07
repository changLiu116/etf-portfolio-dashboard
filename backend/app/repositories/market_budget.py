"""Shared DynamoDB reservations for Twelve Data calls across API workers."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import boto3
from botocore.exceptions import ClientError


class MarketCallBudget:
    def __init__(self, table_name: str, region_name: str):
        self.table_name = table_name
        self.client = boto3.client("dynamodb", region_name=region_name)

    def reserve(self, visitor_sub: str | None = None) -> bool:
        now = datetime.now(UTC)
        day = now.strftime("%Y-%m-%d")
        minute = now.strftime("%Y-%m-%dT%H:%M")
        expiry = int((now + timedelta(days=2)).timestamp())
        counters = [("GLOBAL", f"MINUTE#{minute}", 8), ("GLOBAL", f"DAY#{day}", 700)]
        if visitor_sub is not None:
            counters.append((f"VISITOR#{visitor_sub}", f"DAY#{day}", 40))
        actions = []
        for pk, sk, limit in counters:
            actions.append({"Update": {
                "TableName": self.table_name,
                "Key": {"PK": {"S": f"MARKET_BUDGET#{pk}"}, "SK": {"S": sk}},
                "UpdateExpression": "SET #ttl = :ttl ADD calls :one",
                "ConditionExpression": "attribute_not_exists(calls) OR calls < :limit",
                "ExpressionAttributeNames": {"#ttl": "ttl"},
                "ExpressionAttributeValues": {
                    ":ttl": {"N": str(expiry)}, ":one": {"N": "1"}, ":limit": {"N": str(limit)},
                },
            }})
        try:
            self.client.transact_write_items(TransactItems=actions, ClientRequestToken=str(uuid4()))
            return True
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "TransactionCanceledException" and any(
                reason.get("Code") == "ConditionalCheckFailed"
                for reason in exc.response.get("CancellationReasons", [])
            ):
                return False
            raise
