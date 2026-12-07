"""Account-owned portfolio metadata and visitor limits in DynamoDB."""

from datetime import UTC, datetime
from time import time
from hashlib import sha256
import json
from uuid import uuid4

import boto3
from boto3.dynamodb.conditions import Key
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

from app.core.auth import Principal


class PortfolioLimitError(Exception):
    pass


class AccountExpiredError(Exception):
    pass


class PortfolioConflictError(Exception):
    pass


class PortfolioRepository:
    def __init__(self, table_name: str, region_name: str, owner_portfolio_id: str):
        self.table = boto3.resource("dynamodb", region_name=region_name).Table(table_name)
        self.region_name = region_name
        self.owner_portfolio_id = owner_portfolio_id

    @staticmethod
    def account_key(sub: str) -> str:
        return f"ACCOUNT#{sub}"

    def _owner_metadata_action(self, sub: str) -> dict:
        """Link a legacy default partition without discarding its metadata."""
        key = {"PK": f"PORTFOLIO#{self.owner_portfolio_id}", "SK": "METADATA"}
        existing = self.table.get_item(Key=key, ConsistentRead=True).get("Item")
        if existing is None:
            return {"Put": {"TableName": self.table.name, "Item": {
                "PK": {"S": key["PK"]}, "SK": {"S": "METADATA"},
                "owner_sub": {"S": sub}, "holding_count": {"N": "0"}},
                "ConditionExpression": "attribute_not_exists(PK)"}}
        return {"Update": {"TableName": self.table.name,
            "Key": {"PK": {"S": key["PK"]}, "SK": {"S": "METADATA"}},
            "UpdateExpression": "SET owner_sub = if_not_exists(owner_sub, :sub), holding_count = if_not_exists(holding_count, :zero)",
            "ConditionExpression": "attribute_exists(PK) AND (attribute_not_exists(owner_sub) OR owner_sub = :sub)",
            "ExpressionAttributeValues": {":sub": {"S": sub}, ":zero": {"N": "0"}}}}

    def ensure_initial(self, principal: Principal) -> None:
        """Create one private portfolio once per account; preserve the owner's old partition."""
        portfolio_id = self.owner_portfolio_id if principal.role == "owner" else str(uuid4())
        name = "Default Portfolio" if principal.role == "owner" else "Demo"
        now = datetime.now(UTC).isoformat()
        account_pk = self.account_key(principal.sub)
        state = self.table.get_item(Key={"PK": account_pk, "SK": "STATE"}, ConsistentRead=True).get("Item")
        if state is not None:
            if principal.role == "visitor":
                self._touch_visitor(principal.sub, state)
            elif state.get("role") == "visitor":
                self._promote_owner(principal.sub)
            return
        samples = []
        if principal.role == "visitor":
            for ticker in ("AAPL", "MSFT"):
                holding_id = str(uuid4())
                identity = json.dumps((ticker, "NASDAQ", ""), separators=(",", ":"))
                digest = sha256(identity.encode()).hexdigest()
                samples.extend([
                    {"Put": {"TableName": self.table.name, "Item": {
                        "PK": {"S": f"PORTFOLIO#{portfolio_id}"}, "SK": {"S": f"HOLDING#{holding_id}"},
                        "entity_type": {"S": "holding"}, "holding_id": {"S": holding_id},
                        "ticker": {"S": ticker}, "exchange": {"S": "NASDAQ"}, "currency": {"S": "USD"},
                        "instrument_type": {"S": "Common Stock"}, "created_at": {"S": now}, "updated_at": {"S": now}},
                        "ConditionExpression": "attribute_not_exists(PK)"}},
                    {"Put": {"TableName": self.table.name, "Item": {
                        "PK": {"S": f"PORTFOLIO#{portfolio_id}"}, "SK": {"S": f"HOLDING_IDENTITY#{digest}"},
                        "entity_type": {"S": "holding_identity"}, "holding_id": {"S": holding_id}},
                        "ConditionExpression": "attribute_not_exists(PK)"}},
                ])
        try:
            boto3.client("dynamodb", region_name=self.region_name).transact_write_items(
                TransactItems=[
                    {"Put": {"TableName": self.table.name, "Item": {
                        "PK": {"S": account_pk}, "SK": {"S": "STATE"}, "portfolio_count": {"N": "1"},
                        "role": {"S": principal.role}, "status": {"S": "active"},
                        "last_seen_at": {"N": str(int(time()))},
                        "expires_at": {"N": str(int(time()) + 7 * 86400)}},
                        "ConditionExpression": "attribute_not_exists(PK)"}},
                    {"Put": {"TableName": self.table.name, "Item": {
                        "PK": {"S": account_pk}, "SK": {"S": f"PORTFOLIO#{portfolio_id}"},
                        "portfolio_id": {"S": portfolio_id}, "name": {"S": name}, "created_at": {"S": now}},
                        "ConditionExpression": "attribute_not_exists(PK)"}},
                    self._owner_metadata_action(principal.sub) if principal.role == "owner" else
                    {"Put": {"TableName": self.table.name, "Item": {
                        "PK": {"S": f"PORTFOLIO#{portfolio_id}"}, "SK": {"S": "METADATA"},
                        "owner_sub": {"S": principal.sub}, "holding_count": {"N": str(len(samples) // 2)}},
                        "ConditionExpression": "attribute_not_exists(PK)"}},
                    *samples,
                ],
                ClientRequestToken=str(uuid4()),
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "TransactionCanceledException":
                raise
            # Another request may have initialized the account concurrently.
            state = self.table.get_item(Key={"PK": account_pk, "SK": "STATE"}, ConsistentRead=True).get("Item")
            if state is None:
                raise
            if principal.role == "visitor":
                self._touch_visitor(principal.sub, state)

    def _promote_owner(self, sub: str) -> None:
        """Keep the signup Demo and make legacy owner holdings visible too."""
        account_pk = self.account_key(sub)
        portfolio_id = self.owner_portfolio_id
        directory_key = {"PK": account_pk, "SK": f"PORTFOLIO#{portfolio_id}"}
        existing = self.table.get_item(Key=directory_key, ConsistentRead=True).get("Item")
        actions = [{"Update": {
            "TableName": self.table.name,
            "Key": {"PK": {"S": account_pk}, "SK": {"S": "STATE"}},
            "UpdateExpression": "SET #role = :owner",
            "ConditionExpression": "#status = :active AND #role = :visitor",
            "ExpressionAttributeNames": {"#role": "role", "#status": "status"},
            "ExpressionAttributeValues": {":owner": {"S": "owner"}, ":visitor": {"S": "visitor"}, ":active": {"S": "active"}},
        }}]
        if existing is None:
            now = datetime.now(UTC).isoformat()
            actions[0]["Update"]["UpdateExpression"] += " ADD portfolio_count :one"
            actions[0]["Update"]["ExpressionAttributeValues"][":one"] = {"N": "1"}
            actions.extend([
                {"Put": {"TableName": self.table.name, "Item": {
                    "PK": {"S": account_pk}, "SK": {"S": f"PORTFOLIO#{portfolio_id}"},
                    "portfolio_id": {"S": portfolio_id}, "name": {"S": "Default Portfolio"}, "created_at": {"S": now}},
                    "ConditionExpression": "attribute_not_exists(PK)"}},
                self._owner_metadata_action(sub),
            ])
        try:
            boto3.client("dynamodb", region_name=self.region_name).transact_write_items(TransactItems=actions)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "TransactionCanceledException":
                latest = self.table.get_item(Key={"PK": account_pk, "SK": "STATE"}, ConsistentRead=True).get("Item")
                if latest and latest.get("role") == "owner":
                    return
            raise

    def _touch_visitor(self, sub: str, state: dict) -> None:
        if state.get("status") != "active" or state.get("role") != "visitor":
            raise AccountExpiredError()
        now = int(time())
        try:
            self.table.update_item(
                Key={"PK": self.account_key(sub), "SK": "STATE"},
                UpdateExpression="SET last_seen_at = :now, expires_at = :expiry",
                ConditionExpression="#status = :active AND #role = :visitor AND expires_at >= :now",
                ExpressionAttributeNames={"#status": "status", "#role": "role"},
                ExpressionAttributeValues={":now": now, ":expiry": now + 7 * 86400, ":active": "active", ":visitor": "visitor"},
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise AccountExpiredError() from exc
            raise

    def list(self, principal: Principal) -> list[dict]:
        self.ensure_initial(principal)
        response = self.table.query(
            KeyConditionExpression=Key("PK").eq(self.account_key(principal.sub)) & Key("SK").begins_with("PORTFOLIO#"),
            ConsistentRead=True,
        )
        return sorted(({"portfolio_id": item["portfolio_id"], "name": item["name"], "created_at": item["created_at"],
                        "is_default": principal.role == "owner" and item["portfolio_id"] == self.owner_portfolio_id}
                       for item in response["Items"]), key=lambda item: item["created_at"])

    def owns(self, principal: Principal, portfolio_id: str) -> bool:
        self.ensure_initial(principal)
        item = self.table.get_item(
            Key={"PK": self.account_key(principal.sub), "SK": f"PORTFOLIO#{portfolio_id}"},
            ConsistentRead=True,
        ).get("Item")
        return item is not None

    def create(self, principal: Principal, name: str) -> dict:
        self.ensure_initial(principal)
        portfolio_id = str(uuid4())
        now = datetime.now(UTC).isoformat()
        pk = self.account_key(principal.sub)
        limit = 2 if principal.role == "visitor" else 100
        client = boto3.client("dynamodb", region_name=self.region_name)
        try:
            client.transact_write_items(TransactItems=[
                {"Update": {"TableName": self.table.name, "Key": {"PK": {"S": pk}, "SK": {"S": "STATE"}},
                    "UpdateExpression": "ADD portfolio_count :one", "ConditionExpression": "portfolio_count < :limit AND #status = :active",
                    "ExpressionAttributeNames": {"#status": "status"},
                    "ExpressionAttributeValues": {":one": {"N": "1"}, ":limit": {"N": str(limit)}, ":active": {"S": "active"}}}},
                {"Put": {"TableName": self.table.name, "Item": {"PK": {"S": pk}, "SK": {"S": f"PORTFOLIO#{portfolio_id}"},
                    "portfolio_id": {"S": portfolio_id}, "name": {"S": name}, "created_at": {"S": now}},
                    "ConditionExpression": "attribute_not_exists(PK)"}},
                {"Put": {"TableName": self.table.name, "Item": {"PK": {"S": f"PORTFOLIO#{portfolio_id}"}, "SK": {"S": "METADATA"},
                    "owner_sub": {"S": principal.sub}, "holding_count": {"N": "0"}},
                    "ConditionExpression": "attribute_not_exists(PK)"}},
            ])
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "TransactionCanceledException":
                raise PortfolioLimitError() from exc
            raise
        return {"portfolio_id": portfolio_id, "name": name, "created_at": now, "is_default": False}

    def rename(self, principal: Principal, portfolio_id: str, name: str) -> bool:
        if not self.owns(principal, portfolio_id):
            return False
        self.table.update_item(Key={"PK": self.account_key(principal.sub), "SK": f"PORTFOLIO#{portfolio_id}"},
                               UpdateExpression="SET #name = :name", ConditionExpression="attribute_exists(PK)",
                               ExpressionAttributeNames={"#name": "name"}, ExpressionAttributeValues={":name": name})
        return True

    def delete(self, principal: Principal, portfolio_id: str) -> bool:
        if not self.owns(principal, portfolio_id):
            return False
        pk = f"PORTFOLIO#{portfolio_id}"
        items = []
        query = {"KeyConditionExpression": Key("PK").eq(pk), "ConsistentRead": True}
        while True:
            page = self.table.query(**query)
            items.extend(page.get("Items", []))
            if "LastEvaluatedKey" not in page:
                break
            query["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        holding_count = sum(item["SK"].startswith("HOLDING#") for item in items)
        metadata = next((item for item in items if item["SK"] == "METADATA"), None)
        if metadata is None:
            raise PortfolioConflictError()
        if metadata.get("holding_count") != holding_count:
            try:
                self.table.update_item(
                    Key={"PK": pk, "SK": "METADATA"},
                    UpdateExpression="SET holding_count = :actual",
                    ConditionExpression="holding_count = :previous",
                    ExpressionAttributeValues={":actual": holding_count, ":previous": metadata.get("holding_count", 0)},
                )
            except ClientError as exc:
                if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                    raise PortfolioConflictError("Portfolio changed; retry deletion") from exc
                raise
        serializer = TypeSerializer()
        def wire(item: dict) -> dict:
            return {key: serializer.serialize(value) for key, value in item.items()}
        actions = [
            {"Update": {"TableName": self.table.name,
                        "Key": wire({"PK": self.account_key(principal.sub), "SK": "STATE"}),
                        "UpdateExpression": "ADD portfolio_count :minus_one",
                        "ConditionExpression": "portfolio_count > :zero AND #status = :active",
                        "ExpressionAttributeNames": {"#status": "status"},
                        "ExpressionAttributeValues": {":minus_one": {"N": "-1"}, ":zero": {"N": "0"}, ":active": {"S": "active"}}}},
            {"Delete": {"TableName": self.table.name,
                        "Key": wire({"PK": self.account_key(principal.sub), "SK": f"PORTFOLIO#{portfolio_id}"}),
                        "ConditionExpression": "attribute_exists(PK)"}},
            {"Delete": {"TableName": self.table.name, "Key": wire({"PK": pk, "SK": "METADATA"}),
                        "ConditionExpression": "holding_count = :expected",
                        "ExpressionAttributeValues": {":expected": {"N": str(holding_count)}}}},
            *({"Delete": {"TableName": self.table.name, "Key": wire({"PK": pk, "SK": item["SK"]})}}
              for item in items if item["SK"] != "METADATA"),
        ]
        if len(actions) > 100:
            raise PortfolioConflictError("Remove some holdings before deleting this portfolio")
        try:
            boto3.client("dynamodb", region_name=self.region_name).transact_write_items(TransactItems=actions)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "TransactionCanceledException":
                raise PortfolioConflictError() from exc
            raise
        return True
