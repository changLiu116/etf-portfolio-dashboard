"""Provider credits are reserved atomically across workers and accounts."""

from unittest.mock import Mock, patch

from botocore.exceptions import ClientError

from app.repositories.market_budget import MarketCallBudget


def test_market_budget_reserves_global_and_visitor_counters_together() -> None:
    client = Mock()
    with patch("app.repositories.market_budget.boto3.client", return_value=client):
        assert MarketCallBudget("table", "us-east-2").reserve("visitor-1")
    actions = client.transact_write_items.call_args.kwargs["TransactItems"]
    assert len(actions) == 3
    assert [action["Update"]["ExpressionAttributeValues"][":limit"]["N"] for action in actions] == ["8", "700", "40"]
    assert actions[2]["Update"]["Key"]["PK"]["S"] == "MARKET_BUDGET#VISITOR#visitor-1"


def test_market_budget_rejects_exhausted_counter_without_provider_call() -> None:
    client = Mock()
    client.transact_write_items.side_effect = ClientError({
        "Error": {"Code": "TransactionCanceledException", "Message": "limit"},
        "CancellationReasons": [{"Code": "None"}, {"Code": "ConditionalCheckFailed"}],
    }, "TransactWriteItems")
    with patch("app.repositories.market_budget.boto3.client", return_value=client):
        assert not MarketCallBudget("table", "us-east-2").reserve()
