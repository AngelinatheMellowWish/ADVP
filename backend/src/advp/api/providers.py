"""Provider CRUD, connectivity, model, and usage endpoints."""

from __future__ import annotations

import shutil
from datetime import UTC, datetime, timedelta
from typing import NoReturn

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy.orm import Session

from advp import audit
from advp.api.deps import DbSession
from advp.api.schemas import (
    ProviderCapabilitiesResponse,
    ProviderCreate,
    ProviderModelsResponse,
    ProviderSecurityStatus,
    ProviderSummary,
    ProviderTestResponse,
    ProviderUpdate,
    ProviderUsageRecord,
    ProviderUsageSummary,
)
from advp.config import get_settings
from advp.costs import provider_usage_summary
from advp.eu2_settings import runtime_setting
from advp.llm import credentials, pricing
from advp.llm import providers as provider_service
from advp.llm.client import ProviderError
from advp.models import LlmUsage, Provider

router = APIRouter(prefix="/providers", tags=["providers"])


def _not_found(provider_id: str) -> NoReturn:
    raise HTTPException(
        status_code=404,
        detail={"code": "provider_not_found", "message": f"provider was not found: {provider_id}"},
    )


def _provider_or_404(session: Session, provider_id: str) -> Provider:
    provider = provider_service.get_provider(session, provider_id)
    if provider is None:
        _not_found(provider_id)
    return provider


def _raise_credential(exc: credentials.CredentialError) -> NoReturn:
    raise HTTPException(
        status_code=exc.status_code,
        detail={"code": exc.code, "message": str(exc), "hint": exc.hint},
    )


def _raise_provider(exc: ProviderError) -> NoReturn:
    raise HTTPException(
        status_code=exc.status_code,
        detail={"code": exc.code, "message": str(exc), "hint": exc.hint},
    )


def _confirm_full_egress(egress_mode: str | None, confirmed: bool) -> None:
    if egress_mode == "full" and not confirmed:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "egress_confirmation_required",
                "message": "full-data egress requires explicit confirmation",
                "hint": "set confirm_full_data=true after reviewing the data to be sent",
            },
        )


def _as_aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


@router.get("", response_model=list[ProviderSummary])
def list_providers(session: DbSession) -> list[Provider]:
    return provider_service.list_providers(session)


@router.post("", response_model=ProviderSummary, status_code=201)
def create_provider(payload: ProviderCreate, session: DbSession) -> Provider:
    _confirm_full_egress(payload.egress_mode, payload.confirm_full_data)
    try:
        provider = provider_service.create_provider(session, payload)
    except credentials.CredentialError as exc:
        _raise_credential(exc)
    audit.record_event(
        session,
        "provider_created",
        target_type="provider",
        target_id=provider.id,
        detail=payload.model_dump(),
    )
    return provider


@router.get("/security", response_model=ProviderSecurityStatus)
def security_status(session: DbSession) -> dict[str, object]:
    providers = provider_service.list_providers(session)
    settings = get_settings()
    return {
        "credential_storage": "Windows Credential Manager",
        "log_redaction": bool(runtime_setting(settings, "log_redaction")),
        "full_egress_requires_confirmation": True,
        "key_scan": "gitleaks" if shutil.which("gitleaks") else "unavailable",
        "providers_with_key": sum(1 for provider in providers if provider.has_key),
        "providers_without_key": sum(1 for provider in providers if not provider.has_key),
    }


@router.get("/model-price-presets")
def model_price_presets(
    model: str | None = Query(default=None),
) -> dict[str, object]:
    """Return editable per-million-token presets, optionally matched to a model."""
    return {
        "presets": pricing.PRICE_PRESETS,
        "matched": pricing.find_preset(model) if model else None,
    }


@router.get("/{provider_id}", response_model=ProviderSummary)
def get_provider(provider_id: str, session: DbSession) -> Provider:
    return _provider_or_404(session, provider_id)


@router.patch("/{provider_id}", response_model=ProviderSummary)
def update_provider(
    provider_id: str,
    payload: ProviderUpdate,
    session: DbSession,
) -> Provider:
    provider = _provider_or_404(session, provider_id)
    _confirm_full_egress(payload.egress_mode, payload.confirm_full_data)
    try:
        updated = provider_service.update_provider(session, provider, payload)
    except credentials.CredentialError as exc:
        _raise_credential(exc)
    audit.record_event(
        session,
        "provider_updated",
        target_type="provider",
        target_id=provider_id,
        detail=payload.model_dump(exclude_unset=True),
    )
    return updated


@router.delete("/credentials")
def clear_provider_credentials(
    session: DbSession,
    confirm: bool = Query(default=False),
) -> dict[str, int]:
    if not confirm:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "confirmation_required",
                "message": "clearing provider credentials requires explicit confirmation",
                "hint": "review the impact and retry with confirm=true",
            },
        )
    try:
        cleared = provider_service.clear_provider_credentials(session)
    except credentials.CredentialError as exc:
        _raise_credential(exc)
    audit.record_event(
        session,
        "provider_credentials_cleared",
        target_type="provider",
        detail={"cleared": cleared},
    )
    return {"cleared": cleared}


@router.delete("/{provider_id}", status_code=204)
def delete_provider(provider_id: str, session: DbSession) -> Response:
    provider = _provider_or_404(session, provider_id)
    provider_name = provider.name
    try:
        provider_service.delete_provider(session, provider)
    except credentials.CredentialError as exc:
        _raise_credential(exc)
    audit.record_event(
        session,
        "provider_deleted",
        target_type="provider",
        target_id=provider_id,
        detail={"name": provider_name},
    )
    return Response(status_code=204)


@router.post("/{provider_id}/test", response_model=ProviderTestResponse)
def test_provider(provider_id: str, session: DbSession) -> dict[str, object]:
    provider = _provider_or_404(session, provider_id)
    try:
        result = provider_service.test_provider(provider)
    except credentials.CredentialError as exc:
        _raise_credential(exc)
    except ProviderError as exc:
        _raise_provider(exc)
    return {
        "ok": result.ok,
        "latency_ms": result.latency_ms,
        "models_supported": result.models_supported,
        "message": result.message,
    }


@router.get("/{provider_id}/models", response_model=ProviderModelsResponse)
def list_models(provider_id: str, session: DbSession) -> dict[str, object]:
    provider = _provider_or_404(session, provider_id)
    try:
        result = provider_service.list_provider_models(provider)
    except credentials.CredentialError as exc:
        _raise_credential(exc)
    except ProviderError as exc:
        _raise_provider(exc)
    return {"models": result.models, "latency_ms": result.latency_ms}


@router.get(
    "/{provider_id}/capabilities",
    response_model=ProviderCapabilitiesResponse,
)
def capabilities(provider_id: str, session: DbSession) -> dict[str, object]:
    provider = _provider_or_404(session, provider_id)
    return {
        "provider_id": provider.id,
        "kind": provider.kind,
        "model": provider.model,
        "source": "matrix",
        "capabilities": provider_service.capability_matrix(provider),
    }


@router.post(
    "/{provider_id}/capabilities/probe",
    response_model=ProviderCapabilitiesResponse,
)
def probe_capabilities(provider_id: str, session: DbSession) -> dict[str, object]:
    provider = _provider_or_404(session, provider_id)
    try:
        result = provider_service.test_provider(provider)
    except credentials.CredentialError as exc:
        _raise_credential(exc)
    except ProviderError as exc:
        _raise_provider(exc)
    return {
        "provider_id": provider.id,
        "kind": provider.kind,
        "model": provider.model,
        "source": "probe",
        "capabilities": provider_service.capability_matrix(provider),
        "latency_ms": result.latency_ms,
        "models_supported": result.models_supported,
        "message": result.message,
    }


@router.get("/{provider_id}/usage/summary", response_model=ProviderUsageSummary)
def usage_summary(
    provider_id: str,
    session: DbSession,
    days: int = Query(default=7, ge=1, le=90),
) -> dict[str, object]:
    _provider_or_404(session, provider_id)
    return provider_usage_summary(session, provider_id, days=days)


@router.get("/{provider_id}/usage", response_model=list[ProviderUsageRecord])
def list_usage(
    provider_id: str,
    session: DbSession,
    limit: int = Query(default=50, ge=1, le=500),
) -> list[object]:
    _provider_or_404(session, provider_id)
    return list(provider_service.provider_usage(session, provider_id, limit=limit))


@router.get(
    "/{provider_id}/usage/recent",
    response_model=list[ProviderUsageRecord],
)
def recent_usage(
    provider_id: str,
    session: DbSession,
    hours: int = Query(default=24, ge=1, le=168),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[LlmUsage]:
    _provider_or_404(session, provider_id)
    cutoff = datetime.now(UTC) - timedelta(hours=hours)
    rows = provider_service.provider_usage(session, provider_id, limit=500)
    return [row for row in rows if _as_aware(row.created_at) >= cutoff][:limit]
