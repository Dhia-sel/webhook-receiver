import boto3
import pytest
from botocore.exceptions import ClientError
from moto import mock_aws

from common import dynamo

TABLE = "events-test"
NOW = 1_800_000_000


@pytest.fixture(autouse=True)
def fake_dynamodb(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("TABLE_NAME", TABLE)
    with mock_aws():
        boto3.client("dynamodb").create_table(
            TableName=TABLE,
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "event_id", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "event_id", "KeyType": "HASH"}],
        )
        dynamo.reset_table_cache()
        yield
        dynamo.reset_table_cache()


def test_register_new_event():
    assert dynamo.register_event("evt_1", now=NOW) is True
    item = dynamo.get_event("evt_1")
    assert item["status"] == "RECEIVED"
    assert int(item["received_at"]) == NOW
    assert int(item["expires_at"]) == NOW + dynamo.TTL_SECONDS


def test_register_duplicate_returns_false():
    assert dynamo.register_event("evt_1", now=NOW) is True
    assert dynamo.register_event("evt_1", now=NOW + 10) is False
    assert int(dynamo.get_event("evt_1")["received_at"]) == NOW


def test_release_removes_received_event():
    dynamo.register_event("evt_1", now=NOW)
    dynamo.release_event("evt_1")
    assert dynamo.get_event("evt_1") is None


def test_release_keeps_processed_event():
    dynamo.register_event("evt_1", now=NOW)
    dynamo.mark_processing("evt_1")
    dynamo.mark_processed("evt_1", "2026/12/16/evt_1.json", now=NOW)
    dynamo.release_event("evt_1")
    assert dynamo.get_event("evt_1")["status"] == "PROCESSED"


def test_mark_processing_unknown_event_returns_false():
    assert dynamo.mark_processing("inconnu") is False
    assert dynamo.get_event("inconnu") is None


def test_mark_processing_sets_status():
    dynamo.register_event("evt_1", now=NOW)
    assert dynamo.mark_processing("evt_1") is True
    assert dynamo.get_event("evt_1")["status"] == "PROCESSING"


def test_mark_processing_can_be_retried_after_crash():
    dynamo.register_event("evt_1", now=NOW)
    assert dynamo.mark_processing("evt_1") is True
    assert dynamo.mark_processing("evt_1") is True


def test_mark_processing_refused_after_processed():
    dynamo.register_event("evt_1", now=NOW)
    dynamo.mark_processing("evt_1")
    dynamo.mark_processed("evt_1", "k.json", now=NOW)
    assert dynamo.mark_processing("evt_1") is False
    assert dynamo.get_event("evt_1")["status"] == "PROCESSED"


def test_mark_processed_stores_key_and_time():
    dynamo.register_event("evt_1", now=NOW)
    dynamo.mark_processed("evt_1", "2026/12/16/evt_1.json", now=NOW + 5)
    item = dynamo.get_event("evt_1")
    assert item["status"] == "PROCESSED"
    assert item["s3_key"] == "2026/12/16/evt_1.json"
    assert int(item["processed_at"]) == NOW + 5


def test_mark_processed_unknown_event_raises():
    with pytest.raises(ClientError):
        dynamo.mark_processed("inconnu", "k.json", now=NOW)


def test_get_unknown_event_returns_none():
    assert dynamo.get_event("inconnu") is None