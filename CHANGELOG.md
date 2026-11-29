# Changelog

## [Unreleased]

### Added
- `AlfaBankClient` — async-клиент Alfa API (h2h): выписки, сводка оборотов, customer-info.
- Вебхуки: CRUD `/v1/webhooks` (`client.webhooks.create/list/get/patch/delete`), модели
  `Webhook*` и типизированный разбор доставки `parse_webhook_events` (массив событий).
- Две схемы аутентификации (`ApiKey`, `Bearer`) + `token_provider` для внешнего управления токенами.
- Экспериментальный модуль `alfabank.oauth` (обмен кода, refresh, кэширующий провайдер).
- Идемпотентные ретраи с backoff, опциональный rate limiter, маппинг ошибок API.
- Модели pydantic v2 с `Decimal` для денежных сумм; проверены на моках банка.

### Changed
- `client.customer.info()` переведён на официальный путь `GET /v2/customer-info`
  (было `/jp/v2/customer-info`).
- Поддерживаются только Python 3.13–3.15: `requires-python = ">=3.13,<3.16"`,
  классификаторы 3.10–3.12 убраны, Ruff `target-version` поднят до `py313`.
- Подняты минимальные версии прямых зависимостей: build (hatchling, hatch-vcs),
  runtime (httpx, pydantic) и dev (pytest, pytest-asyncio, pytest-cov, respx, ruff, mypy).
- Управление зависимостями и CI переведены на uv; добавлен `uv.lock`.
