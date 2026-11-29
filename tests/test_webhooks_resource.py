"""WebhooksResource tests over respx against the official /v1/webhooks contract."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
import respx

from alfabank._transport import RetryPolicy, Transport
from alfabank.auth import ApiKeyAuth
from alfabank.exceptions import AlfaBankValidationError
from alfabank.models.webhooks import Webhook, WebhookObject, WebhookPage
from alfabank.resources.webhooks import WebhooksResource
from tests.conftest import TEST_BASE_URL

from .test_webhooks_models import OFFICIAL_WEBHOOK, OFFICIAL_WEBHOOK_LIST

WEBHOOK_ID = "f9f8c674-7a2a-4297-bdb8-ddd3013de3a3"
CALLBACK_URI = "https://webhook.partner.ru/api/v1/webhook-events"
ACCOUNTS = ["40702810800000000001", "40702810800000000004", "40702810800000000007"]


@pytest.fixture
async def webhooks() -> AsyncIterator[WebhooksResource]:
    transport = Transport(
        token_provider=ApiKeyAuth("test-key"),
        base_url=TEST_BASE_URL,
        retry_policy=RetryPolicy(max_retries=0, backoff_factor=0.0),
    )
    try:
        yield WebhooksResource(transport)
    finally:
        await transport.aclose()


def _body(route: respx.Route) -> Any:
    return json.loads(route.calls.last.request.content.decode("utf-8"))


async def test_create_posts_official_body(
    webhooks: WebhooksResource, mock_api: respx.MockRouter
) -> None:
    # Official create-webhook v1: success status is 201 (Created).
    route = mock_api.post("/api/v1/webhooks").mock(
        return_value=httpx.Response(201, json=OFFICIAL_WEBHOOK)
    )
    webhook = await webhooks.create(CALLBACK_URI, accounts=ACCOUNTS)
    assert isinstance(webhook, Webhook)
    assert webhook.id == WEBHOOK_ID
    assert webhook.object is WebhookObject.UL_TRANSACTION_DEFAULT
    assert route.call_count == 1
    assert _body(route) == {
        "object": "ul_transaction_default",
        "data": {"accounts": ACCOUNTS},
        "callbackUri": CALLBACK_URI,
        "version": 1,
    }


async def test_create_without_accounts_subscribes_to_all(
    webhooks: WebhooksResource, mock_api: respx.MockRouter
) -> None:
    route = mock_api.post("/api/v1/webhooks").mock(
        return_value=httpx.Response(201, json=OFFICIAL_WEBHOOK)
    )
    await webhooks.create(CALLBACK_URI)
    body = _body(route)
    assert body == {"object": "ul_transaction_default", "callbackUri": CALLBACK_URI, "version": 1}
    assert "data" not in body


async def test_list_sends_object_and_pagination(
    webhooks: WebhooksResource, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/api/v1/webhooks").mock(
        return_value=httpx.Response(200, json=OFFICIAL_WEBHOOK_LIST)
    )
    page = await webhooks.list(offset=45, limit=10)
    assert isinstance(page, WebhookPage)
    assert page.pagination is not None
    assert page.pagination.total_count == 100
    assert len(page.items) == 2
    request = route.calls.last.request
    assert request.url.params["object"] == "ul_transaction_default"
    assert request.url.params["offset"] == "45"
    assert request.url.params["limit"] == "10"


async def test_list_without_pagination_omits_params(
    webhooks: WebhooksResource, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get("/api/v1/webhooks").mock(
        return_value=httpx.Response(200, json={"items": []})
    )
    page = await webhooks.list()
    assert page.items == []
    request = route.calls.last.request
    assert request.url.params["object"] == "ul_transaction_default"
    assert "offset" not in request.url.params
    assert "limit" not in request.url.params


async def test_get_hits_id_path_with_object_query(
    webhooks: WebhooksResource, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get(f"/api/v1/webhooks/{WEBHOOK_ID}").mock(
        return_value=httpx.Response(200, json=OFFICIAL_WEBHOOK)
    )
    webhook = await webhooks.get(WEBHOOK_ID)
    assert isinstance(webhook, Webhook)
    assert webhook.callback_uri == CALLBACK_URI
    request = route.calls.last.request
    assert request.url.path == f"/api/v1/webhooks/{WEBHOOK_ID}"
    assert request.url.params["object"] == "ul_transaction_default"


async def test_patch_edits_via_put_with_partial_body(
    webhooks: WebhooksResource, mock_api: respx.MockRouter
) -> None:
    # Official edit-webhook v1: the edit endpoint is PUT /v1/webhooks/{id}.
    route = mock_api.put(f"/api/v1/webhooks/{WEBHOOK_ID}").mock(
        return_value=httpx.Response(200, json=OFFICIAL_WEBHOOK)
    )
    webhook = await webhooks.patch(WEBHOOK_ID, enabled=True, accounts=ACCOUNTS)
    assert isinstance(webhook, Webhook)
    assert route.call_count == 1
    assert _body(route) == {
        "object": "ul_transaction_default",
        "enabled": True,
        "data": {"accounts": ACCOUNTS},
    }


async def test_patch_sends_only_provided_fields(
    webhooks: WebhooksResource, mock_api: respx.MockRouter
) -> None:
    route = mock_api.put(f"/api/v1/webhooks/{WEBHOOK_ID}").mock(
        return_value=httpx.Response(200, json=OFFICIAL_WEBHOOK)
    )
    await webhooks.patch(WEBHOOK_ID, enabled=False)
    assert _body(route) == {"object": "ul_transaction_default", "enabled": False}


async def test_delete_sends_object_query_and_accepts_200_empty(
    webhooks: WebhooksResource, mock_api: respx.MockRouter
) -> None:
    # Official delete-webhook v1: success status is 200 with an empty body.
    route = mock_api.delete(f"/api/v1/webhooks/{WEBHOOK_ID}").mock(
        return_value=httpx.Response(200)
    )
    result = await webhooks.delete(WEBHOOK_ID)
    assert result is None
    request = route.calls.last.request
    assert request.url.path == f"/api/v1/webhooks/{WEBHOOK_ID}"
    assert request.url.params["object"] == "ul_transaction_default"


@pytest.mark.parametrize("bad_id", ["", "   ", None, "a/b", "/", "a?b", "a#b", "?"])
async def test_id_validation(
    webhooks: WebhooksResource, bad_id: Any
) -> None:
    with pytest.raises(AlfaBankValidationError):
        await webhooks.get(bad_id)
    with pytest.raises(AlfaBankValidationError):
        await webhooks.patch(bad_id, enabled=False)
    with pytest.raises(AlfaBankValidationError):
        await webhooks.delete(bad_id)


async def test_id_is_stripped_before_use(
    webhooks: WebhooksResource, mock_api: respx.MockRouter
) -> None:
    route = mock_api.get(f"/api/v1/webhooks/{WEBHOOK_ID}").mock(
        return_value=httpx.Response(200, json=OFFICIAL_WEBHOOK)
    )
    await webhooks.get(f"  {WEBHOOK_ID}  ")
    assert route.calls.last.request.url.path == f"/api/v1/webhooks/{WEBHOOK_ID}"


@pytest.mark.parametrize("bad_uri", ["", "   ", None, 42])
async def test_create_callback_uri_validation(
    webhooks: WebhooksResource, bad_uri: Any
) -> None:
    with pytest.raises(AlfaBankValidationError):
        await webhooks.create(bad_uri)


@pytest.mark.parametrize("bad_uri", ["", "   ", 42])
async def test_patch_callback_uri_validation(
    webhooks: WebhooksResource, bad_uri: Any
) -> None:
    with pytest.raises(AlfaBankValidationError):
        await webhooks.patch(WEBHOOK_ID, callback_uri=bad_uri)


@pytest.mark.parametrize("bad_accounts", [["123"], ["4070281080000000000X"], [42]])
async def test_accounts_validation(
    webhooks: WebhooksResource, bad_accounts: list[Any]
) -> None:
    with pytest.raises(AlfaBankValidationError):
        await webhooks.create(CALLBACK_URI, accounts=bad_accounts)
    with pytest.raises(AlfaBankValidationError):
        await webhooks.patch(WEBHOOK_ID, accounts=bad_accounts)
