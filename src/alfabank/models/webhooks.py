"""Models for /v1/webhooks CRUD and webhook delivery payloads.

Wire shapes follow the official Alfa API documentation (create-webhook,
get-lists-webhooks, edit-webhook, delete-webhook and partner-webhook v1
articles). The delivery payload is a JSON array of events; each event's
``data`` block is the statement transaction shape, so it reuses
:class:`alfabank.models.statement.Transaction`.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Annotated, Any

from pydantic import Field, TypeAdapter

from alfabank.models.common import _AlfaBase, coerce_to_enum
from alfabank.models.statement import Transaction


class WebhookObject(str, Enum):
    """Событие, на которое подписывается вебхук (поле object)."""

    UL_TRANSACTION_DEFAULT = "ul_transaction_default"  # получение выписки


class WebhookActionType(str, Enum):
    """Тип действия в доставленном событии (поле actionType)."""

    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"


class WebhookData(_AlfaBase):
    """Дополнительные данные подписки: фильтр по счетам."""

    accounts: list[str] = Field(default_factory=list)


class Webhook(_AlfaBase):
    """Вебхук: ответ create/get/edit и элемент списка."""

    id: str | None = None
    object: Annotated[WebhookObject | str, coerce_to_enum(WebhookObject)] | None = None
    enabled: bool | None = None
    data: WebhookData | None = None
    callback_uri: str | None = None
    version: int | None = None


class WebhookCreate(_AlfaBase):
    """Тело POST /v1/webhooks."""

    callback_uri: str
    object: Annotated[WebhookObject | str, coerce_to_enum(WebhookObject)] = (
        WebhookObject.UL_TRANSACTION_DEFAULT
    )
    data: WebhookData | None = None
    version: int = 1


class WebhookUpdate(_AlfaBase):
    """Тело PUT /v1/webhooks/{id}: ``object`` отправляется всегда, остальные поля — только переданные."""

    object: Annotated[WebhookObject | str, coerce_to_enum(WebhookObject)] = (
        WebhookObject.UL_TRANSACTION_DEFAULT
    )
    enabled: bool | None = None
    data: WebhookData | None = None
    callback_uri: str | None = None
    version: int | None = None


class WebhookPagePagination(_AlfaBase):
    """Блок pagination в ответе GET /v1/webhooks."""

    limit: int | None = None
    offset: int | None = None
    total_count: int | None = None


class WebhookPage(_AlfaBase):
    """Ответ GET /v1/webhooks: страница вебхуков + пагинация."""

    pagination: WebhookPagePagination | None = None
    items: list[Webhook] = Field(default_factory=list)


class WebhookEvent(_AlfaBase):
    """Одно событие из тела доставки вебхука (массив по официальному примеру)."""

    action_type: Annotated[WebhookActionType | str, coerce_to_enum(WebhookActionType)] | None = (
        None
    )
    event_time: datetime | None = None
    object: Annotated[WebhookObject | str, coerce_to_enum(WebhookObject)] | None = None
    organization_id: str | None = None
    sub: str | None = None
    data: Transaction | None = None


_EVENTS_ADAPTER: TypeAdapter[list[WebhookEvent]] = TypeAdapter(list[WebhookEvent])


def parse_webhook_events(payload: Any) -> list[WebhookEvent]:
    """Разобрать тело доставки вебхука (официальный формат — массив событий)."""
    return _EVENTS_ADAPTER.validate_python(payload)
