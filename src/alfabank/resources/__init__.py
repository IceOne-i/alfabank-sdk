"""API resource classes."""

from alfabank.resources.customer import CustomerResource
from alfabank.resources.statements import StatementsResource
from alfabank.resources.webhooks import WebhooksResource

__all__ = ["CustomerResource", "StatementsResource", "WebhooksResource"]
