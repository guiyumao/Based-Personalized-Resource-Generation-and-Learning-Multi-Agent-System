"""Academic-system adapters exposed through a single registry."""

from __future__ import annotations

from services.teacher_service.app.services.jw_providers.base import (
    JwAuthError,
    JwConfigError,
    JwError,
    JwFetchError,
    JwFetchResult,
    JwProvider,
)
from services.teacher_service.app.services.jw_providers.demo import DemoJwProvider
from services.teacher_service.app.services.jw_providers.zhengfang import ZhengfangJwProvider

# Registered adapters. New schools/systems can be added here without touching
# the API or persistence layer.
PROVIDERS: dict[str, JwProvider] = {
    provider.code: provider
    for provider in (DemoJwProvider(), ZhengfangJwProvider())
}


def get_provider(code: str) -> JwProvider | None:
    return PROVIDERS.get(str(code or "").strip().lower())


def list_providers() -> list[JwProvider]:
    return list(PROVIDERS.values())


def provider_for_school(school) -> JwProvider | None:
    """Build the adapter configured for one school from the catalog.

    Returns ``None`` when the school's system has no server-side adapter (only a
    one-click jump + file import) or is not onboarded yet. The selector itself
    stays data-driven: adding a school never requires a code change here.
    """

    from services.teacher_service.app.services.jw_portal_probe import SYSTEM_TYPES

    system_code = getattr(school, "system_code", "") or ""
    meta = SYSTEM_TYPES.get(system_code)
    if not meta or not meta.get("provider"):
        return None
    if getattr(school, "status", "") != "active" or not getattr(school, "base_url", ""):
        return None
    provider_code = meta["provider"]
    if provider_code == "zhengfang":
        return ZhengfangJwProvider(
            base_url=school.base_url,
            flavor=meta.get("flavor") or "auto",
            login_path=school.login_path or None,
            school_name=school.name,
        )
    if provider_code == "demo":
        return get_provider("demo")
    return None


__all__ = [
    "JwAuthError",
    "JwConfigError",
    "JwError",
    "JwFetchError",
    "JwFetchResult",
    "JwProvider",
    "PROVIDERS",
    "get_provider",
    "list_providers",
    "provider_for_school",
]
