import os
import time

import boto3
from botocore.exceptions import ClientError

TTL_SECONDS = 30 * 24 * 3600

_table = None


def _get_table():
    global _table
    if _table is None:
        _table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return _table


def reset_table_cache() -> None:
    global _table
    _table = None


def _is_condition_failure(err: ClientError) -> bool:
    return err.response["Error"]["Code"] == "ConditionalCheckFailedException"


def register_event(event_id: str, now: int | None = None) -> bool:
    now = int(time.time()) if now is None else now
    try:
        _get_table().put_item(
            Item={
                "event_id": event_id,
                "status": "RECEIVED",
                "received_at": now,
                "expires_at": now + TTL_SECONDS,
            },
            ConditionExpression="attribute_not_exists(event_id)",
        )
    except ClientError as err:
        if _is_condition_failure(err):
            return False
        raise
    return True


def release_event(event_id: str) -> None:
    try:
        _get_table().delete_item(
            Key={"event_id": event_id},
            ConditionExpression="#s = :received",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":received": "RECEIVED"},
        )
    except ClientError as err:
        if not _is_condition_failure(err):
            raise


def mark_processing(event_id: str) -> bool:
    try:
        _get_table().update_item(
            Key={"event_id": event_id},
            UpdateExpression="SET #s = :processing",
            ConditionExpression="attribute_exists(event_id) AND #s <> :processed",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":processing": "PROCESSING",
                ":processed": "PROCESSED",
            },
        )
    except ClientError as err:
        if _is_condition_failure(err):
            return False
        raise
    return True


def mark_processed(event_id: str, s3_key: str, now: int | None = None) -> None:
    now = int(time.time()) if now is None else now
    _get_table().update_item(
        Key={"event_id": event_id},
        UpdateExpression="SET #s = :processed, s3_key = :key, processed_at = :now",
        ConditionExpression="attribute_exists(event_id)",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={
            ":processed": "PROCESSED",
            ":key": s3_key,
            ":now": now,
        },
    )


def get_event(event_id: str) -> dict | None:
    response = _get_table().get_item(Key={"event_id": event_id})
    return response.get("Item")