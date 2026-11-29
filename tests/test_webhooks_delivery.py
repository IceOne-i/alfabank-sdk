# ruff: noqa: RUF001
"""Webhook delivery payload tests with the official partner-webhook example.

The payload below is the official delivery example from the partner-webhook v1
article (Wayback snapshot): a JSON array of events, each carrying actionType,
eventTime, object, organizationId, sub and the transaction data block with
transactionId and account details.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from alfabank.enums import Direction, OperationCode
from alfabank.models.webhooks import (
    WebhookActionType,
    WebhookEvent,
    WebhookObject,
    parse_webhook_events,
)

# Official partner-webhook v1 delivery example (array of two events).
OFFICIAL_DELIVERY = [
    {
        "actionType": "update",
        "eventTime": "2022-01-12T00:00:00",
        "object": "ul_transaction_default",
        "organizationId": "vvvvvv",
        "sub": "f7490296-1ae1-11ec-9621-0242ac130002",
        "data": {
            "amount": {"amount": 1.00, "currencyName": "RUR"},
            "amountRub": {"amount": 1.00, "currencyName": "RUR"},
            "correspondingAccount": "30101810200000000593",
            "direction": "CREDIT",
            "documentDate": "2022-01-12",
            "filial": 'АО "АЛЬФА-БАНК" г Москва',
            "number": "178",
            "operationCode": "01",
            "operationDate": "2022-01-12T00:00:00",
            "paymentPurpose": "Перевод собственных средств. НДС не облагается.",
            "priority": "5",
            "revaln": None,
            "uuid": "9084d309-b30b-5083-9a54-d4522472e11a",
            "transactionId": "1220112MOCO#DS4001415",
            "rurTransfer": {
                "cartInfo": {
                    "documentCode": None,
                    "documentContent": None,
                    "documentDate": None,
                    "documentNumber": None,
                    "paymentNumber": None,
                    "restAmount": None,
                },
                "deliveryKind": "электронно",
                "departmentalInfo": {
                    "uip": "1",
                    "drawerStatus101": "01",
                    "kbk": "18210102010011000110",
                    "oktmo": "12301000",
                    "reasonCode106": "ТП",
                    "taxPeriod107": "ГД.01.2022",
                    "docNumber108": "123",
                    "docDate109": "12.01.2022",
                    "paymentKind110": "1",
                },
                "payeeAccount": "40702810301300000763",
                "payeeBankBic": "044525593",
                "payeeBankCorrAccount": "30101810200000000593",
                "payeeBankName": 'АО "АЛЬФА-БАНК" г Москва',
                "payeeInn": "0140237176",
                "payeeKpp": "770801001",
                "payeeName": "Полное наименование Орг № 11329",
                "payerAccount": "40702810701300000761",
                "payerBankBic": "044525593",
                "payerBankCorrAccount": "30101810200000000593",
                "payerBankName": 'АО "АЛЬФА-БАНК" г Москва',
                "payerInn": "0140237176",
                "payerKpp": "770801001",
                "payerName": "Полное наименование Орг № 11329",
                "payingCondition": None,
                "purposeCode": "2",
                "receiptDate": "2022-01-12",
                "valueDate": "2022-01-12",
            },
        },
    },
    {
        "actionType": "create",
        "eventTime": "2022-01-12T12:00:00",
        "object": "ul_transaction_default",
        "organizationId": "vvvvvv",
        "sub": "f7490296-1ae1-11ec-9621-0242ac130002",
        "data": {
            "amount": {"amount": 5.00, "currencyName": "RUR"},
            "amountRub": {"amount": 5.00, "currencyName": "RUR"},
            "correspondingAccount": "30101810200000000593",
            "direction": "CREDIT",
            "documentDate": "2022-01-12",
            "filial": 'АО "АЛЬФА-БАНК" г Москва',
            "number": "178",
            "operationCode": "01",
            "operationDate": "2022-01-12T00:00:00",
            "paymentPurpose": "Перевод собственных средств. НДС не облагается.",
            "priority": "5",
            "revaln": None,
            "uuid": "9084d309-b30b-5083-9a54-d4522472e11a",
            "transactionId": "1220112MOCO#DS4001415",
        },
    },
]


def test_parse_official_delivery_array() -> None:
    events = parse_webhook_events(OFFICIAL_DELIVERY)
    assert len(events) == 2

    first = events[0]
    assert isinstance(first, WebhookEvent)
    assert first.action_type is WebhookActionType.UPDATE
    assert first.event_time == datetime(2022, 1, 12, 0, 0, 0)
    assert first.object is WebhookObject.UL_TRANSACTION_DEFAULT
    assert first.organization_id == "vvvvvv"
    assert first.sub == "f7490296-1ae1-11ec-9621-0242ac130002"

    data = first.data
    assert data is not None
    assert data.transaction_id == "1220112MOCO#DS4001415"
    assert data.uuid == "9084d309-b30b-5083-9a54-d4522472e11a"
    assert data.direction is Direction.CREDIT
    assert data.operation_code is OperationCode.PAYMENT_ORDER
    assert data.amount is not None
    assert data.amount.amount == Decimal("1.00")
    assert data.amount.currency_name == "RUR"
    assert data.corresponding_account == "30101810200000000593"
    assert data.rur_transfer is not None
    assert data.rur_transfer.payee_account == "40702810301300000763"
    assert data.rur_transfer.payer_account == "40702810701300000761"
    assert data.rur_transfer.departmental_info is not None
    assert data.rur_transfer.departmental_info.kbk == "18210102010011000110"

    second = events[1]
    assert second.action_type is WebhookActionType.CREATE
    assert second.data is not None
    assert second.data.amount is not None
    assert second.data.amount.amount == Decimal("5.00")


def test_delete_action_type_parses_to_enum() -> None:
    events = parse_webhook_events([{"actionType": "delete", "object": "ul_transaction_default"}])
    assert events[0].action_type is WebhookActionType.DELETE


def test_unknown_action_type_degrades_to_str() -> None:
    events = parse_webhook_events(
        [{"actionType": "some_future_action", "object": "ul_transaction_default"}]
    )
    assert events[0].action_type == "some_future_action"


def test_non_array_payload_is_rejected() -> None:
    with pytest.raises(ValidationError):
        parse_webhook_events({"actionType": "create"})
