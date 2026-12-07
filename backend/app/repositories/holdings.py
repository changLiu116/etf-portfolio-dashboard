"""DynamoDB persistence for ETF holdings."""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
import json
from time import sleep
from typing import Any
from uuid import uuid4

import boto3
from boto3.dynamodb.conditions import Key
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

from app.core.markets import canonical_exchange
from app.models.holding import HoldingCreate, HoldingResponse


class DuplicateHoldingError(Exception):
    """The portfolio already has this instrument in the same account."""


class HoldingConflictError(Exception):
    """A holding changed after it was read."""


class HoldingLimitError(Exception):
    """A visitor portfolio already contains the maximum number of holdings."""


class HoldingRepository:
    """Store and retrieve holdings from a DynamoDB table."""

    def __init__(
        self,
        table_name: str,
        region_name: str,
        portfolio_id: str,
        holding_limit: int | None = None,
        owner_sub: str | None = None,
        track_count: bool = False,
    ) -> None:
        self._table = boto3.resource(
            "dynamodb",
            region_name=region_name,
        ).Table(table_name)
        self._client = boto3.client("dynamodb", region_name=region_name)
        self._table_name = table_name
        self._partition_key = f"PORTFOLIO#{portfolio_id}"
        self._portfolio_id = portfolio_id
        self._holding_limit = holding_limit
        self._owner_sub = owner_sub
        self._track_count = track_count or holding_limit is not None

    def create(self, holding: HoldingCreate) -> HoldingResponse:
        if self.has_duplicate(holding):
            raise DuplicateHoldingError()
        holding_id = str(uuid4())
        timestamp = datetime.now(UTC)
        response = HoldingResponse(
            **holding.model_dump(),
            holding_id=holding_id,
            created_at=timestamp,
            updated_at=timestamp,
        )
        self._write_with_identity(response, old_identity=None)
        return response

    def list(self) -> list[HoldingResponse]:
        holdings = []
        query = {
            "KeyConditionExpression": (
                Key("PK").eq(self._partition_key)
                & Key("SK").begins_with("HOLDING#")
            ),
            "ConsistentRead": True,
        }
        while True:
            response = self._table.query(**query)
            holdings.extend(self._from_item(item) for item in response.get("Items", []))
            last_key = response.get("LastEvaluatedKey")
            if not last_key:
                return holdings
            query["ExclusiveStartKey"] = last_key

    def has_duplicate(self, holding: HoldingCreate, exclude_id: str | None = None) -> bool:
        identity = self._identity(holding)
        return any(
            existing.holding_id != exclude_id and self._identity(existing) == identity
            for existing in self.list()
        )

    @staticmethod
    def _identity(holding: HoldingCreate) -> tuple[str, str, str]:
        return (
            holding.ticker.upper(),
            canonical_exchange(holding.exchange.upper()),
            (holding.account or "").casefold(),
        )

    def get(self, holding_id: str) -> HoldingResponse | None:
        response = self._table.get_item(
            Key=self._key(holding_id),
            ConsistentRead=True,
        )
        item = response.get("Item")
        return self._from_item(item) if item else None

    def update(
        self,
        holding_id: str,
        holding: HoldingCreate,
    ) -> HoldingResponse | None:
        existing = self.get(holding_id)
        if existing is None:
            return None
        if self.has_duplicate(holding, exclude_id=holding_id):
            raise DuplicateHoldingError()
        updated = HoldingResponse(
            **holding.model_dump(),
            holding_id=holding_id,
            created_at=existing.created_at,
            updated_at=datetime.now(UTC),
        )
        if self._identity(existing) == self._identity(holding):
            self._transact([{"Put": self._holding_put(updated, existing)}])
        else:
            self._write_with_identity(updated, old_identity=existing)
        return updated

    def delete(self, holding_id: str) -> bool:
        existing = self.get(holding_id)
        if existing is None:
            return False
        self._transact([
            {"Delete": {
                "TableName": self._table_name,
                "Key": self._serialize(self._key(holding_id)),
                "ConditionExpression": "#updated = :expected",
                "ExpressionAttributeNames": {"#updated": "updated_at"},
                "ExpressionAttributeValues": {":expected": {"S": existing.updated_at.isoformat()}},
            }},
            {"Delete": {"TableName": self._table_name, "Key": self._serialize(self._identity_key(existing))}},
            *([self._count_action(-1)] if self._track_count else []),
        ])
        return True

    def _write_with_identity(
        self, holding: HoldingResponse, old_identity: HoldingResponse | None
    ) -> None:
        marker = {
            **self._identity_key(holding),
            "entity_type": "holding_identity",
            "holding_id": holding.holding_id,
        }
        actions = [
            {"Put": self._holding_put(holding, old_identity)},
            {"Put": {
                "TableName": self._table_name,
                "Item": self._serialize(marker),
                "ConditionExpression": "attribute_not_exists(PK)",
            }},
        ]
        if old_identity is not None:
            actions.append({"Delete": {
                "TableName": self._table_name,
                "Key": self._serialize(self._identity_key(old_identity)),
            }})
        elif self._track_count:
            actions.append(self._count_action(1))
        self._transact(actions)

    def _count_action(self, delta: int) -> dict[str, Any]:
        update: dict[str, Any] = {
            "TableName": self._table_name,
            "Key": self._serialize({"PK": self._partition_key, "SK": "METADATA"}),
            "UpdateExpression": "ADD holding_count :delta",
            "ConditionExpression": (
                "attribute_exists(PK) AND holding_count < :limit"
                if delta > 0 and self._holding_limit is not None
                else "attribute_exists(PK) AND holding_count > :zero"
                if delta < 0 else "attribute_exists(PK)"
            ),
            "ExpressionAttributeValues": {":delta": {"N": str(delta)}},
        }
        if delta > 0 and self._holding_limit is not None:
            update["ExpressionAttributeValues"][":limit"] = {"N": str(self._holding_limit)}
        elif delta < 0:
            update["ExpressionAttributeValues"][":zero"] = {"N": "0"}
        return {"Update": update}

    def _holding_put(
        self, holding: HoldingResponse, existing: HoldingResponse | None
    ) -> dict[str, Any]:
        put: dict[str, Any] = {
            "TableName": self._table_name,
            "Item": self._serialize(self._to_item(holding)),
        }
        if existing is None:
            put["ConditionExpression"] = "attribute_not_exists(PK)"
        else:
            put["ConditionExpression"] = "#updated = :expected"
            put["ExpressionAttributeNames"] = {"#updated": "updated_at"}
            put["ExpressionAttributeValues"] = {":expected": {"S": existing.updated_at.isoformat()}}
        return put

    def _transact(self, actions: list[dict[str, Any]]) -> None:
        if self._owner_sub is not None:
            actions = [*actions, {"ConditionCheck": {
                "TableName": self._table_name,
                "Key": self._serialize({"PK": f"ACCOUNT#{self._owner_sub}", "SK": f"PORTFOLIO#{self._portfolio_id}"}),
                "ConditionExpression": "attribute_exists(PK)",
            }}]
            if self._holding_limit is not None:
                actions.append({"ConditionCheck": {
                    "TableName": self._table_name,
                    "Key": self._serialize({"PK": f"ACCOUNT#{self._owner_sub}", "SK": "STATE"}),
                    "ConditionExpression": "#status = :active",
                    "ExpressionAttributeNames": {"#status": "status"},
                    "ExpressionAttributeValues": {":active": {"S": "active"}},
                }})
        token = str(uuid4())
        for attempt in range(3):
            try:
                self._client.transact_write_items(
                    TransactItems=actions,
                    ClientRequestToken=token,
                )
                return
            except ClientError as exc:
                reasons = exc.response.get("CancellationReasons") or []
                failed_actions = [
                    action for action, reason in zip(actions, reasons)
                    if reason.get("Code") == "ConditionalCheckFailed"
                ]
                if any(
                    "Put" in action
                    and action["Put"].get("Item", {}).get("SK", {}).get("S", "").startswith("HOLDING_IDENTITY#")
                    for action in failed_actions
                ):
                    raise DuplicateHoldingError() from exc
                if any("Update" in action and action["Update"].get("UpdateExpression") == "ADD holding_count :delta" for action in failed_actions):
                    if self._holding_limit is not None and any(
                        "Update" in action and action["Update"].get("ExpressionAttributeValues", {}).get(":delta") == {"N": "1"}
                        for action in failed_actions
                    ):
                        raise HoldingLimitError() from exc
                    raise HoldingConflictError() from exc
                if failed_actions:
                    raise HoldingConflictError() from exc
                if any(reason.get("Code") == "TransactionConflict" for reason in reasons):
                    if attempt < 2:
                        sleep(0.05 * (2 ** attempt))
                        continue
                    raise HoldingConflictError() from exc
                raise

    def _identity_key(self, holding: HoldingCreate) -> dict[str, str]:
        canonical = json.dumps(self._identity(holding), separators=(",", ":"))
        digest = sha256(canonical.encode()).hexdigest()
        return {"PK": self._partition_key, "SK": f"HOLDING_IDENTITY#{digest}"}

    @staticmethod
    def _serialize(item: dict[str, Any]) -> dict[str, Any]:
        serializer = TypeSerializer()
        return {name: serializer.serialize(value) for name, value in item.items()}

    def _key(self, holding_id: str) -> dict[str, str]:
        return {
            "PK": self._partition_key,
            "SK": f"HOLDING#{holding_id}",
        }

    def _to_item(self, holding: HoldingResponse) -> dict[str, Any]:
        holding_data = holding.model_dump(exclude_none=True)
        holding_data["created_at"] = holding.created_at.isoformat()
        holding_data["updated_at"] = holding.updated_at.isoformat()
        item = {
            **self._key(holding.holding_id),
            "entity_type": "holding",
            **holding_data,
        }
        return item

    @staticmethod
    def _from_item(item: dict[str, Any]) -> HoldingResponse:
        application_fields = {
            key: value
            for key, value in item.items()
            if key not in {"PK", "SK", "entity_type"}
        }
        return HoldingResponse.model_validate(application_fields)

