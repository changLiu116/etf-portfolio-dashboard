"""Delete visitor accounts inactive for seven days and their portfolio data.

Run daily with a dedicated IAM role. The account STATE item is retained as a
retry marker and then a deleted-state marker so a still-valid access token
cannot recreate an expired account.
"""

import os
from datetime import datetime
from time import time

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError


def cleanup(table, cognito, user_pool_id: str, now: int | None = None, owner_sub: str | None = None) -> int:
    now = int(time()) if now is None else now
    deleted = 0
    scan = {
        "FilterExpression": Attr("SK").eq("STATE") & Attr("role").eq("visitor")
        & ((Attr("status").eq("active") & Attr("expires_at").lte(now)) | Attr("status").eq("deleting")),
        "ConsistentRead": True,
    }
    while True:
        page = table.scan(**scan)
        for account in page.get("Items", []):
            pk = account["PK"]
            sub = pk.removeprefix("ACCOUNT#")
            if sub == owner_sub:
                continue
            try:
                table.update_item(
                    Key={"PK": pk, "SK": "STATE"},
                    UpdateExpression="SET #status = :deleting",
                    ConditionExpression="#role = :visitor AND ((#status = :active AND expires_at <= :now) OR #status = :deleting)",
                    ExpressionAttributeNames={"#status": "status", "#role": "role"},
                    ExpressionAttributeValues={":active": "active", ":deleting": "deleting", ":visitor": "visitor", ":now": now},
                )
            except ClientError as exc:
                if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                    continue  # The account was active again before we claimed it.
                raise

            directory_query = {"KeyConditionExpression": Key("PK").eq(pk) & Key("SK").begins_with("PORTFOLIO#"), "ConsistentRead": True}
            while True:
                directory_page = table.query(**directory_query)
                for directory in directory_page.get("Items", []):
                    portfolio_pk = f"PORTFOLIO#{directory['portfolio_id']}"
                    item_query = {"KeyConditionExpression": Key("PK").eq(portfolio_pk), "ConsistentRead": True}
                    while True:
                        items = table.query(**item_query)
                        with table.batch_writer() as batch:
                            for item in items.get("Items", []):
                                batch.delete_item(Key={"PK": item["PK"], "SK": item["SK"]})
                        if "LastEvaluatedKey" not in items:
                            break
                        item_query["ExclusiveStartKey"] = items["LastEvaluatedKey"]
                    table.delete_item(Key={"PK": directory["PK"], "SK": directory["SK"]})
                if "LastEvaluatedKey" not in directory_page:
                    break
                directory_query["ExclusiveStartKey"] = directory_page["LastEvaluatedKey"]

            try:
                cognito.admin_delete_user(UserPoolId=user_pool_id, Username=sub)
            except cognito.exceptions.UserNotFoundException:
                pass
            table.update_item(Key={"PK": pk, "SK": "STATE"},
                              UpdateExpression="SET #status = :deleted, deleted_at = :now REMOVE expires_at",
                              ConditionExpression="#status = :deleting",
                              ExpressionAttributeNames={"#status": "status"},
                              ExpressionAttributeValues={":deleting": "deleting", ":deleted": "deleted", ":now": now})
            deleted += 1
        if "LastEvaluatedKey" not in page:
            return deleted
        scan["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def cleanup_unconfirmed(cognito, user_pool_id: str, now: int | None = None) -> int:
    """Remove sign-ups that never confirmed their email within seven days."""
    now = int(time()) if now is None else now
    deleted = 0
    request = {"UserPoolId": user_pool_id, "Filter": 'cognito:user_status = "UNCONFIRMED"'}
    while True:
        page = cognito.list_users(**request)
        for user in page.get("Users", []):
            created = user["UserCreateDate"]
            created_at = created.timestamp() if isinstance(created, datetime) else float(created)
            if user.get("UserStatus") == "UNCONFIRMED" and created_at <= now - 7 * 86400:
                cognito.admin_delete_user(UserPoolId=user_pool_id, Username=user["Username"])
                deleted += 1
        if "PaginationToken" not in page:
            return deleted
        request["PaginationToken"] = page["PaginationToken"]


def handler(_event: dict | None, _context: object) -> dict[str, int]:
    """Scheduled Lambda entry point; the same function remains runnable locally."""
    region = os.environ["AWS_REGION"]
    table_name = os.environ["DYNAMODB_TABLE_NAME"]
    pool_id = os.environ["COGNITO_USER_POOL_ID"]
    owner_sub = os.environ["COGNITO_ALLOWED_SUB"]
    if not owner_sub or owner_sub == "pending-owner":
        raise RuntimeError("Set COGNITO_ALLOWED_SUB to the verified owner subject before visitor cleanup")
    cognito = boto3.client("cognito-idp", region_name=region)
    count = cleanup(boto3.resource("dynamodb", region_name=region).Table(table_name), cognito, pool_id, owner_sub=owner_sub)
    unconfirmed = cleanup_unconfirmed(cognito, pool_id)
    print(f"Removed {count} expired visitor accounts and {unconfirmed} unconfirmed sign-ups")
    return {"expired_visitors": count, "unconfirmed_signups": unconfirmed}


if __name__ == "__main__":
    handler(None, None)
