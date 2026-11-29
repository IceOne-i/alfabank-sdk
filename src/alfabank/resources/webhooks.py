# ruff: noqa: RUF002
"""Webhooks resource: CRUD over /v1/webhooks (official webhook API v1)."""

from __future__ import annotations

import re
from collections.abc import Sequence

from alfabank.exceptions import AlfaBankValidationError
from alfabank.models.webhooks import (
    Webhook,
    WebhookCreate,
    WebhookData,
    WebhookObject,
    WebhookPage,
    WebhookUpdate,
)
from alfabank.resources._base import Resource

_ACCOUNT_RE = re.compile(r"^\d{20}$")


def _object_value(object: WebhookObject | str) -> str:
    return object.value if isinstance(object, WebhookObject) else object


def _validate_webhook_id(webhook_id: str) -> str:
    if not isinstance(webhook_id, str):
        raise AlfaBankValidationError("webhook_id must be a non-empty string")
    cleaned = webhook_id.strip()
    if not cleaned or any(char in cleaned for char in "/?#"):
        raise AlfaBankValidationError(
            "webhook_id must be a non-empty string without '/', '?' or '#'"
        )
    return cleaned


def _validate_callback_uri(callback_uri: str) -> str:
    if not isinstance(callback_uri, str) or not callback_uri.strip():
        raise AlfaBankValidationError("callback_uri must be a non-empty string")
    return callback_uri


def _webhook_data(accounts: Sequence[str] | None) -> WebhookData | None:
    if accounts is None:
        return None
    for account in accounts:
        if not isinstance(account, str) or not _ACCOUNT_RE.match(account):
            raise AlfaBankValidationError(
                "accounts entries must be 20-digit account number strings, "
                f"got {account!r}"
            )
    return WebhookData(accounts=list(accounts))


class WebhooksResource(Resource):
    """Управление вебхуками: подписка на события выписки по счетам."""

    # ---- POST /v1/webhooks ----
    async def create(
        self,
        callback_uri: str,
        *,
        accounts: Sequence[str] | None = None,
        object: WebhookObject | str = WebhookObject.UL_TRANSACTION_DEFAULT,
        version: int = 1,
    ) -> Webhook:
        """Создать вебхук (ответ 201). Без ``accounts`` подписка — на все доступные счета."""
        payload = WebhookCreate(
            callback_uri=_validate_callback_uri(callback_uri),
            object=_object_value(object),
            data=_webhook_data(accounts),
            version=version,
        )
        response = await self._transport.request(
            "POST",
            "/v1/webhooks",
            json_body=payload.model_dump(by_alias=True, exclude_none=True, mode="json"),
        )
        return Webhook.model_validate(response.json_body)

    # ---- GET /v1/webhooks ----
    async def list(
        self,
        *,
        object: WebhookObject | str = WebhookObject.UL_TRANSACTION_DEFAULT,
        offset: int | None = None,
        limit: int | None = None,
    ) -> WebhookPage:
        """Список вебхуков с пагинацией (offset/limit)."""
        response = await self._transport.request(
            "GET",
            "/v1/webhooks",
            params={"object": _object_value(object), "offset": offset, "limit": limit},
        )
        return WebhookPage.model_validate(response.json_body)

    # ---- GET /v1/webhooks/{id} ----
    async def get(
        self,
        webhook_id: str,
        *,
        object: WebhookObject | str = WebhookObject.UL_TRANSACTION_DEFAULT,
    ) -> Webhook:
        """Один вебхук по идентификатору."""
        response = await self._transport.request(
            "GET",
            f"/v1/webhooks/{_validate_webhook_id(webhook_id)}",
            params={"object": _object_value(object)},
        )
        return Webhook.model_validate(response.json_body)

    # ---- PUT /v1/webhooks/{id} ----
    async def patch(
        self,
        webhook_id: str,
        *,
        enabled: bool | None = None,
        accounts: Sequence[str] | None = None,
        callback_uri: str | None = None,
        object: WebhookObject | str = WebhookObject.UL_TRANSACTION_DEFAULT,
        version: int | None = None,
    ) -> Webhook:
        """Частичное обновление вебхука: передаются только изменяемые поля.

        Официальный API редактирует вебхук методом PUT (edit-webhook v1);
        ``accounts`` заменяет список целиком — передавайте все счета.
        """
        payload = WebhookUpdate(
            object=_object_value(object),
            enabled=enabled,
            data=_webhook_data(accounts),
            callback_uri=(
                _validate_callback_uri(callback_uri) if callback_uri is not None else None
            ),
            version=version,
        )
        response = await self._transport.request(
            "PUT",
            f"/v1/webhooks/{_validate_webhook_id(webhook_id)}",
            json_body=payload.model_dump(by_alias=True, exclude_none=True, mode="json"),
        )
        return Webhook.model_validate(response.json_body)

    # ---- DELETE /v1/webhooks/{id} ----
    async def delete(
        self,
        webhook_id: str,
        *,
        object: WebhookObject | str = WebhookObject.UL_TRANSACTION_DEFAULT,
    ) -> None:
        """Удалить вебхук. Официальный ответ — 200 с пустым телом."""
        await self._transport.request(
            "DELETE",
            f"/v1/webhooks/{_validate_webhook_id(webhook_id)}",
            params={"object": _object_value(object)},
        )
