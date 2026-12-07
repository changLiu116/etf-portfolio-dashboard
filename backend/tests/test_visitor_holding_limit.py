"""Visitor ticker cap is part of the same transaction as holding creation."""

from unittest.mock import Mock, patch

from app.models.holding import HoldingCreate
from app.repositories.holdings import HoldingRepository


def test_visitor_holding_create_reserves_slot_atomically() -> None:
    table = Mock()
    table.query.return_value = {"Items": []}
    resource = Mock()
    resource.Table.return_value = table
    client = Mock()
    with patch("app.repositories.holdings.boto3.resource", return_value=resource), patch("app.repositories.holdings.boto3.client", return_value=client):
        repo = HoldingRepository("table", "us-east-2", "private-id", holding_limit=20, owner_sub="visitor-1")
        repo.create(HoldingCreate(ticker="AAPL", exchange="NASDAQ", currency="USD"))
    actions = client.transact_write_items.call_args.kwargs["TransactItems"]
    count = next(item["Update"] for item in actions if "Update" in item)
    assert count["Key"] == {"PK": {"S": "PORTFOLIO#private-id"}, "SK": {"S": "METADATA"}}
    assert count["ExpressionAttributeValues"][":limit"] == {"N": "20"}
    assert actions[-2]["ConditionCheck"]["Key"] == {"PK": {"S": "ACCOUNT#visitor-1"}, "SK": {"S": "PORTFOLIO#private-id"}}
    assert actions[-1]["ConditionCheck"]["Key"] == {"PK": {"S": "ACCOUNT#visitor-1"}, "SK": {"S": "STATE"}}


def test_owner_created_portfolio_tracks_holdings_without_visitor_cap() -> None:
    table = Mock()
    table.query.return_value = {"Items": []}
    resource = Mock()
    resource.Table.return_value = table
    client = Mock()
    with patch("app.repositories.holdings.boto3.resource", return_value=resource), patch("app.repositories.holdings.boto3.client", return_value=client):
        repo = HoldingRepository("table", "us-east-2", "owner-created", track_count=True)
        repo.create(HoldingCreate(ticker="AAPL", exchange="NASDAQ", currency="USD"))
    actions = client.transact_write_items.call_args.kwargs["TransactItems"]
    count = next(item["Update"] for item in actions if "Update" in item)
    assert count["Key"] == {"PK": {"S": "PORTFOLIO#owner-created"}, "SK": {"S": "METADATA"}}
    assert count["ConditionExpression"] == "attribute_exists(PK)"
    assert count["ExpressionAttributeValues"] == {":delta": {"N": "1"}}
