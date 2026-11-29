"""Webhook CRUD models tests with the official documentation examples.

Payloads are copied from the official Alfa API docs (Wayback snapshots):
create-webhook / get-lists-webhooks / edit-webhook v1 articles.
"""

from __future__ import annotations

from alfabank.models.webhooks import (
    Webhook,
    WebhookCreate,
    WebhookData,
    WebhookObject,
    WebhookPage,
    WebhookUpdate,
)

# Official create-webhook v1 response example.
OFFICIAL_WEBHOOK = {
    "id": "f9f8c674-7a2a-4297-bdb8-ddd3013de3a3",
    "object": "ul_transaction_default",
    "enabled": True,
    "data": {
        "accounts": [
            "40702810800000000001",
            "40702810800000000004",
            "40702810800000000007",
        ]
    },
    "callbackUri": "https://webhook.partner.ru/api/v1/webhook-events",
    "version": 1,
}

# Official get-lists-webhooks v1 response example (second item trimmed to one).
OFFICIAL_WEBHOOK_LIST = {
    "pagination": {"limit": 10, "offset": 45, "totalCount": 100},
    "items": [OFFICIAL_WEBHOOK, OFFICIAL_WEBHOOK],
}


def test_webhook_parses_official_example() -> None:
    webhook = Webhook.model_validate(OFFICIAL_WEBHOOK)
    assert webhook.id == "f9f8c674-7a2a-4297-bdb8-ddd3013de3a3"
    assert webhook.object is WebhookObject.UL_TRANSACTION_DEFAULT
    assert webhook.enabled is True
    assert webhook.data is not None
    assert webhook.data.accounts == [
        "40702810800000000001",
        "40702810800000000004",
        "40702810800000000007",
    ]
    assert webhook.callback_uri == "https://webhook.partner.ru/api/v1/webhook-events"
    assert webhook.version == 1


def test_webhook_unknown_object_value_degrades_to_str() -> None:
    webhook = Webhook.model_validate({"id": "x", "object": "some_future_event"})
    assert webhook.object == "some_future_event"


def test_webhook_create_serializes_to_official_body() -> None:
    payload = WebhookCreate(
        callback_uri="https://webhook.partner.ru/api/v1/webhook-events",
        data=WebhookData(
            accounts=[
                "40702810800000000001",
                "40702810800000000004",
                "40702810800000000007",
            ]
        ),
    )
    body = payload.model_dump(by_alias=True, exclude_none=True, mode="json")
    assert body == {
        "object": "ul_transaction_default",
        "data": {
            "accounts": [
                "40702810800000000001",
                "40702810800000000004",
                "40702810800000000007",
            ]
        },
        "callbackUri": "https://webhook.partner.ru/api/v1/webhook-events",
        "version": 1,
    }


def test_webhook_create_without_accounts_omits_data() -> None:
    payload = WebhookCreate(callback_uri="https://webhook.partner.ru/api/v1/webhook-events")
    body = payload.model_dump(by_alias=True, exclude_none=True, mode="json")
    assert body == {
        "object": "ul_transaction_default",
        "callbackUri": "https://webhook.partner.ru/api/v1/webhook-events",
        "version": 1,
    }


def test_webhook_update_serializes_only_set_fields() -> None:
    payload = WebhookUpdate(enabled=False)
    body = payload.model_dump(by_alias=True, exclude_none=True, mode="json")
    assert body == {"object": "ul_transaction_default", "enabled": False}


def test_webhook_page_parses_official_list_example() -> None:
    page = WebhookPage.model_validate(OFFICIAL_WEBHOOK_LIST)
    assert page.pagination is not None
    assert page.pagination.limit == 10
    assert page.pagination.offset == 45
    assert page.pagination.total_count == 100
    assert len(page.items) == 2
    assert page.items[0].object is WebhookObject.UL_TRANSACTION_DEFAULT
