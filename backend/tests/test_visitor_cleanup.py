"""Visitor expiry must retain active accounts and remove expired account data."""

from contextlib import nullcontext
from unittest.mock import Mock, patch

from botocore.exceptions import ClientError

from app.core.auth import Principal
from app.jobs.cleanup_visitors import cleanup, cleanup_unconfirmed, handler
from app.repositories.portfolios import AccountExpiredError, PortfolioLimitError, PortfolioRepository


def test_scheduled_lambda_handler_uses_np_resources() -> None:
    table = Mock()
    resource = Mock()
    resource.Table.return_value = table
    cognito = Mock()
    settings = {
        "AWS_REGION": "us-east-2", "DYNAMODB_TABLE_NAME": "np-table",
        "COGNITO_USER_POOL_ID": "np-pool", "COGNITO_ALLOWED_SUB": "owner-sub",
    }
    with patch.dict("os.environ", settings), \
         patch("app.jobs.cleanup_visitors.boto3.resource", return_value=resource) as dynamodb_resource, \
         patch("app.jobs.cleanup_visitors.boto3.client", return_value=cognito) as cognito_client, \
         patch("app.jobs.cleanup_visitors.cleanup", return_value=2) as remove_expired, \
         patch("app.jobs.cleanup_visitors.cleanup_unconfirmed", return_value=1) as remove_unconfirmed:
        assert handler({}, None) == {"expired_visitors": 2, "unconfirmed_signups": 1}
    dynamodb_resource.assert_called_once_with("dynamodb", region_name="us-east-2")
    resource.Table.assert_called_once_with("np-table")
    cognito_client.assert_called_once_with("cognito-idp", region_name="us-east-2")
    remove_expired.assert_called_once_with(table, cognito, "np-pool", owner_sub="owner-sub")
    remove_unconfirmed.assert_called_once_with(cognito, "np-pool")


def test_scheduled_cleanup_rejects_unconfigured_owner_before_aws_access() -> None:
    settings = {
        "AWS_REGION": "us-east-2", "DYNAMODB_TABLE_NAME": "np-table",
        "COGNITO_USER_POOL_ID": "np-pool", "COGNITO_ALLOWED_SUB": "pending-owner",
    }
    with patch.dict("os.environ", settings), \
         patch("app.jobs.cleanup_visitors.boto3.resource") as resource, \
         patch("app.jobs.cleanup_visitors.boto3.client") as client:
        try:
            handler({}, None)
        except RuntimeError as exc:
            assert "verified owner subject" in str(exc)
        else:
            raise AssertionError("Cleanup must refuse a placeholder owner subject")
    resource.assert_not_called()
    client.assert_not_called()


def test_visitor_activity_extends_expiry_by_seven_days() -> None:
    table = Mock()
    table.get_item.return_value = {"Item": {"status": "active", "role": "visitor"}}
    resource = Mock()
    resource.Table.return_value = table
    with patch("app.repositories.portfolios.boto3.resource", return_value=resource), patch("app.repositories.portfolios.time", return_value=1000):
        repo = PortfolioRepository("table", "us-east-2", "default")
        repo.ensure_initial(Principal("visitor-1", "visitor"))
    assert table.update_item.call_args.kwargs["ExpressionAttributeValues"][":expiry"] == 1000 + 7 * 86400
    assert table.update_item.call_args.kwargs["Key"] == {"PK": "ACCOUNT#visitor-1", "SK": "STATE"}


def test_expired_visitor_cannot_reactivate_during_cleanup() -> None:
    table = Mock()
    table.get_item.return_value = {"Item": {"status": "deleting", "role": "visitor"}}
    resource = Mock()
    resource.Table.return_value = table
    with patch("app.repositories.portfolios.boto3.resource", return_value=resource):
        repo = PortfolioRepository("table", "us-east-2", "default")
        try:
            repo.ensure_initial(Principal("visitor-1", "visitor"))
        except AccountExpiredError:
            pass
        else:
            raise AssertionError("Deleting account must not be revived")


def test_deleted_visitor_token_cannot_recreate_account() -> None:
    table = Mock()
    table.get_item.return_value = {"Item": {"status": "deleted", "role": "visitor"}}
    resource = Mock()
    resource.Table.return_value = table
    with patch("app.repositories.portfolios.boto3.resource", return_value=resource):
        repo = PortfolioRepository("table", "us-east-2", "default")
        try:
            repo.ensure_initial(Principal("visitor-1", "visitor"))
        except AccountExpiredError:
            pass
        else:
            raise AssertionError("Deleted visitor must remain blocked")
    table.update_item.assert_not_called()


def test_owner_promotion_keeps_demo_and_links_existing_default_portfolio() -> None:
    table = Mock()
    table.name = "table"
    table.get_item.side_effect = [{"Item": {"role": "visitor", "status": "active"}}, {}, {}]
    resource = Mock()
    resource.Table.return_value = table
    client = Mock()
    with patch("app.repositories.portfolios.boto3.resource", return_value=resource), patch("app.repositories.portfolios.boto3.client", return_value=client):
        PortfolioRepository("table", "us-east-2", "default").ensure_initial(Principal("owner-sub", "owner"))
    actions = client.transact_write_items.call_args.kwargs["TransactItems"]
    assert actions[0]["Update"]["UpdateExpression"] == "SET #role = :owner ADD portfolio_count :one"
    assert actions[1]["Put"]["Item"]["SK"]["S"] == "PORTFOLIO#default"


def test_owner_initialization_preserves_existing_legacy_metadata() -> None:
    table = Mock()
    table.name = "table"
    table.get_item.side_effect = [{}, {"Item": {"PK": "PORTFOLIO#default", "SK": "METADATA", "holding_count": 3}}]
    resource = Mock()
    resource.Table.return_value = table
    client = Mock()
    with patch("app.repositories.portfolios.boto3.resource", return_value=resource), patch("app.repositories.portfolios.boto3.client", return_value=client):
        PortfolioRepository("table", "us-east-2", "default").ensure_initial(Principal("owner-sub", "owner"))
    action = client.transact_write_items.call_args.kwargs["TransactItems"][2]["Update"]
    assert action["Key"]["PK"] == {"S": "PORTFOLIO#default"}
    assert "if_not_exists(holding_count" in action["UpdateExpression"]
    assert action["ConditionExpression"].endswith("owner_sub = :sub)")


def test_new_visitor_gets_private_demo_with_two_seed_holdings() -> None:
    table = Mock()
    table.name = "table"
    table.get_item.return_value = {}
    resource = Mock()
    resource.Table.return_value = table
    client = Mock()
    with patch("app.repositories.portfolios.boto3.resource", return_value=resource), patch("app.repositories.portfolios.boto3.client", return_value=client):
        PortfolioRepository("table", "us-east-2", "default").ensure_initial(Principal("visitor-a", "visitor"))
    actions = client.transact_write_items.call_args.kwargs["TransactItems"]
    assert actions[0]["Put"]["Item"]["PK"] == {"S": "ACCOUNT#visitor-a"}
    portfolio_id = actions[1]["Put"]["Item"]["portfolio_id"]["S"]
    assert portfolio_id != "default"
    assert actions[1]["Put"]["Item"]["name"] == {"S": "Demo"}
    assert actions[2]["Put"]["Item"]["holding_count"] == {"N": "2"}
    assert {item["Put"]["Item"]["ticker"]["S"] for item in actions[3:] if "ticker" in item["Put"]["Item"]} == {"AAPL", "MSFT"}


def test_portfolio_ownership_uses_cognito_account_partition() -> None:
    table = Mock()
    table.get_item.side_effect = [
        {"Item": {"role": "visitor", "status": "active"}},
        {"Item": {"portfolio_id": "private-p"}},
        {"Item": {"role": "visitor", "status": "active"}},
        {},
    ]
    resource = Mock()
    resource.Table.return_value = table
    with patch("app.repositories.portfolios.boto3.resource", return_value=resource):
        repo = PortfolioRepository("table", "us-east-2", "default")
        assert repo.owns(Principal("visitor-a", "visitor"), "private-p")
        assert not repo.owns(Principal("visitor-b", "visitor"), "private-p")
    keys = [call.kwargs["Key"] for call in table.get_item.call_args_list]
    assert keys[1] == {"PK": "ACCOUNT#visitor-a", "SK": "PORTFOLIO#private-p"}
    assert keys[3] == {"PK": "ACCOUNT#visitor-b", "SK": "PORTFOLIO#private-p"}


def test_last_default_portfolio_can_be_deleted_without_reseeding() -> None:
    table = Mock()
    table.name = "table"
    table.get_item.side_effect = [
        {"Item": {"role": "owner", "status": "active"}},
        {"Item": {"portfolio_id": "default"}},
        {"Item": {"role": "owner", "status": "active"}},
    ]
    table.query.side_effect = [
        {"Items": [{"PK": "PORTFOLIO#default", "SK": "METADATA", "holding_count": 0}]},
        {"Items": []},
    ]
    resource = Mock()
    resource.Table.return_value = table
    client = Mock()
    with patch("app.repositories.portfolios.boto3.resource", return_value=resource), patch("app.repositories.portfolios.boto3.client", return_value=client):
        repo = PortfolioRepository("table", "us-east-2", "default")
        assert repo.delete(Principal("owner-sub", "owner"), "default")
        assert repo.list(Principal("owner-sub", "owner")) == []
    actions = client.transact_write_items.call_args.kwargs["TransactItems"]
    assert actions[0]["Update"]["ConditionExpression"] == "portfolio_count > :zero AND #status = :active"
    assert actions[1]["Delete"]["Key"]["SK"] == {"S": "PORTFOLIO#default"}


def test_second_visitor_portfolio_uses_atomic_two_portfolio_limit() -> None:
    table = Mock()
    table.name = "table"
    table.get_item.return_value = {"Item": {"role": "visitor", "status": "active"}}
    resource = Mock()
    resource.Table.return_value = table
    client = Mock()
    with patch("app.repositories.portfolios.boto3.resource", return_value=resource), patch("app.repositories.portfolios.boto3.client", return_value=client):
        repo = PortfolioRepository("table", "us-east-2", "default")
        repo.create(Principal("visitor-1", "visitor"), "Second")
    state_update = client.transact_write_items.call_args.kwargs["TransactItems"][0]["Update"]
    assert state_update["ExpressionAttributeValues"][":limit"] == {"N": "2"}
    assert state_update["ConditionExpression"] == "portfolio_count < :limit AND #status = :active"

    client.transact_write_items.side_effect = ClientError({"Error": {"Code": "TransactionCanceledException", "Message": "limit"}}, "TransactWriteItems")
    with patch("app.repositories.portfolios.boto3.resource", return_value=resource), patch("app.repositories.portfolios.boto3.client", return_value=client):
        try:
            PortfolioRepository("table", "us-east-2", "default").create(Principal("visitor-1", "visitor"), "Third")
        except PortfolioLimitError:
            pass
        else:
            raise AssertionError("A third visitor portfolio must be rejected")


def test_cleanup_removes_portfolio_items_then_cognito_user() -> None:
    account = {"PK": "ACCOUNT#visitor-1", "SK": "STATE", "role": "visitor", "status": "active", "expires_at": 100}
    directory = {"PK": "ACCOUNT#visitor-1", "SK": "PORTFOLIO#p1", "portfolio_id": "p1"}
    items = [{"PK": "PORTFOLIO#p1", "SK": "METADATA"}, {"PK": "PORTFOLIO#p1", "SK": "HOLDING#h1"}]
    table = Mock()
    table.scan.return_value = {"Items": [account]}
    table.query.side_effect = [{"Items": [directory]}, {"Items": items}]
    table.batch_writer.return_value = nullcontext(Mock())
    cognito = Mock()
    assert cleanup(table, cognito, "pool-id", now=101) == 1
    cognito.admin_delete_user.assert_called_once_with(UserPoolId="pool-id", Username="visitor-1")
    deleted_keys = [call.kwargs["Key"] for call in table.delete_item.call_args_list]
    assert {"PK": "ACCOUNT#visitor-1", "SK": "PORTFOLIO#p1"} in deleted_keys
    tombstone = table.update_item.call_args.kwargs
    assert tombstone["Key"] == {"PK": "ACCOUNT#visitor-1", "SK": "STATE"}
    assert "#status = :deleted" in tombstone["UpdateExpression"]
    assert "REMOVE expires_at" in tombstone["UpdateExpression"]


def test_cleanup_retries_after_cognito_user_was_already_deleted() -> None:
    account = {"PK": "ACCOUNT#visitor-1", "SK": "STATE", "role": "visitor", "status": "deleting"}
    table = Mock()
    table.scan.return_value = {"Items": [account]}
    table.query.return_value = {"Items": []}
    cognito = Mock()
    cognito.exceptions.UserNotFoundException = type("UserNotFoundException", (Exception,), {})
    cognito.admin_delete_user.side_effect = cognito.exceptions.UserNotFoundException()
    assert cleanup(table, cognito, "pool-id", now=101) == 1
    assert table.update_item.call_args.kwargs["ExpressionAttributeValues"][":deleted"] == "deleted"


def test_cleanup_skips_account_reactivated_before_claim() -> None:
    table = Mock()
    table.scan.return_value = {"Items": [{"PK": "ACCOUNT#visitor-1", "SK": "STATE"}]}
    table.update_item.side_effect = ClientError({"Error": {"Code": "ConditionalCheckFailedException", "Message": "active"}}, "UpdateItem")
    cognito = Mock()
    assert cleanup(table, cognito, "pool-id", now=101) == 0
    cognito.admin_delete_user.assert_not_called()


def test_cleanup_never_deletes_configured_owner_during_promotion() -> None:
    table = Mock()
    table.scan.return_value = {"Items": [{"PK": "ACCOUNT#owner-sub", "SK": "STATE", "role": "visitor"}]}
    cognito = Mock()
    assert cleanup(table, cognito, "pool-id", now=1000000, owner_sub="owner-sub") == 0
    table.update_item.assert_not_called()
    cognito.admin_delete_user.assert_not_called()


def test_cleanup_unconfirmed_preserves_recent_signups() -> None:
    cognito = Mock()
    cognito.list_users.return_value = {"Users": [
        {"Username": "old", "UserStatus": "UNCONFIRMED", "UserCreateDate": 100},
        {"Username": "new", "UserStatus": "UNCONFIRMED", "UserCreateDate": 2000000},
    ]}
    assert cleanup_unconfirmed(cognito, "pool-id", now=100 + 7 * 86400) == 1
    cognito.admin_delete_user.assert_called_once_with(UserPoolId="pool-id", Username="old")
