from __future__ import annotations

from dataclasses import dataclass

from ..openrouter.client import OpenRouterClient
from .catalog import CatalogService
from .credits import CreditsService
from .keys import KeysService
from .policies import PolicyService
from .pricing import PricingService
from .quickstarts import QuickstartsService


@dataclass(slots=True)
class Services:
    catalog: CatalogService
    pricing: PricingService
    keys: KeysService
    policies: PolicyService
    credits: CreditsService
    quickstarts: QuickstartsService


def create_services(client: OpenRouterClient) -> Services:
    catalog = CatalogService(client)
    pricing = PricingService(client, catalog)
    keys = KeysService(client)
    policies = PolicyService(client, keys)
    return Services(
        catalog=catalog,
        pricing=pricing,
        keys=keys,
        policies=policies,
        credits=CreditsService(client),
        quickstarts=QuickstartsService(),
    )
