"""Unit tests for DynamoDB holding serialization."""

from decimal import Decimal
from unittest.mock import Mock, patch

import pytest
from botocore.exceptions import ClientError

from app.models.holding import HoldingCreate
from app.repositories.holdings import DuplicateHoldingError, HoldingRepository


def test_create_omits_private_fields_and_preserves_decimal_numbers() -> None:
    table = Mock()
    table.query.return_value = {"Items": []}
    dynamodb = Mock()
    dynamodb.Table.return_value = table
    client = Mock()

    with patch("app.repositories.holdings.boto3.resource", return_value=dynamodb), patch(
        "app.repositories.holdings.boto3.client", return_value=client
    ):
        repository = HoldingRepository(
            table_name="test-table",
            region_name="us-east-2",
            portfolio_id="default",
        )

    created = repository.create(
        HoldingCreate(
            ticker="xgro",
            exchange="tsx",
            currency="CAD",
            average_cost=Decimal("27.42"),
        )
    )

    actions = client.transact_write_items.call_args.kwargs["TransactItems"]
    item = actions[0]["Put"]["Item"]
    marker = actions[1]["Put"]
    assert item["PK"] == {"S": "PORTFOLIO#default"}
    assert item["SK"] == {"S": f"HOLDING#{created.holding_id}"}
    assert item["average_cost"] == {"N": "27.42"}
    assert "quantity" not in item
    assert "account" not in item
    assert marker["Item"]["SK"]["S"].startswith("HOLDING_IDENTITY#")
    assert marker["ConditionExpression"] == "attribute_not_exists(PK)"


def test_atomic_identity_marker_rejects_concurrent_duplicate() -> None:
    table = Mock()
    table.query.return_value = {"Items": []}
    resource = Mock()
    resource.Table.return_value = table
    client = Mock()
    client.transact_write_items.side_effect = ClientError(
        {
            "Error": {"Code": "TransactionCanceledException", "Message": "cancelled"},
            "CancellationReasons": [{"Code": "None"}, {"Code": "ConditionalCheckFailed"}],
        },
        "TransactWriteItems",
    )
    with patch("app.repositories.holdings.boto3.resource", return_value=resource), patch(
        "app.repositories.holdings.boto3.client", return_value=client
    ):
        repository = HoldingRepository("test-table", "us-east-2", "default")

    with pytest.raises(DuplicateHoldingError):
        repository.create(HoldingCreate(ticker="VTI", exchange="NYSE ARCA", currency="USD"))


def test_exchange_aliases_share_same_uniqueness_marker() -> None:
    resource = Mock()
    with patch("app.repositories.holdings.boto3.resource", return_value=resource), patch(
        "app.repositories.holdings.boto3.client", return_value=Mock()
    ):
        repository = HoldingRepository("test-table", "us-east-2", "default")

    arca = HoldingCreate(ticker="VTI", exchange="NYSE ARCA", currency="USD")
    nyse = HoldingCreate(ticker="VTI", exchange="NYSE", currency="USD")
    assert repository._identity_key(arca) == repository._identity_key(nyse)


def test_transaction_conflict_retries_with_same_request_token() -> None:
    table = Mock()
    table.query.return_value = {"Items": []}
    resource = Mock()
    resource.Table.return_value = table
    client = Mock()
    conflict = ClientError(
        {
            "Error": {"Code": "TransactionCanceledException", "Message": "conflict"},
            "CancellationReasons": [{"Code": "TransactionConflict"}, {"Code": "None"}],
        },
        "TransactWriteItems",
    )
    client.transact_write_items.side_effect = [conflict, {}]
    with patch("app.repositories.holdings.boto3.resource", return_value=resource), patch(
        "app.repositories.holdings.boto3.client", return_value=client
    ), patch("app.repositories.holdings.sleep"):
        repository = HoldingRepository("test-table", "us-east-2", "default")
        repository.create(HoldingCreate(ticker="VTI", exchange="NYSE", currency="USD"))

    first, second = client.transact_write_items.call_args_list
    assert first.kwargs["ClientRequestToken"] == second.kwargs["ClientRequestToken"]


def test_transaction_error_follows_action_order() -> None:
    resource = Mock()
    client = Mock()
    client.transact_write_items.side_effect = ClientError(
        {
            "Error": {"Code": "TransactionCanceledException", "Message": "cancelled"},
            "CancellationReasons": [{"Code": "ConditionalCheckFailed"}, {"Code": "None"}],
        },
        "TransactWriteItems",
    )
    with patch("app.repositories.holdings.boto3.resource", return_value=resource), patch(
        "app.repositories.holdings.boto3.client", return_value=client
    ):
        repository = HoldingRepository("test-table", "us-east-2", "default")

    marker = {"Put": {"Item": {"SK": {"S": "HOLDING_IDENTITY#hash"}}}}
    holding = {"Put": {"Item": {"SK": {"S": "HOLDING#uuid"}}}}
    with pytest.raises(DuplicateHoldingError):
        repository._transact([marker, holding])

