from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status

from kivora.ai.provider import PROVIDER_PRESETS
from kivora.api.deps import get_context
from kivora.core.config import ConfigValidationError, ConfigWriteError
from kivora.core.context import AppContext
from kivora.core.secrets import SecretStoreError
from kivora.schemas import (
    AIModelProbeOut,
    AIModelsRequest,
    AIModelsResponse,
    AITestRequest,
    AITestResponse,
    APIKeyUpdate,
    ConfigOut,
    ConfigUpdate,
    FolderPickRequest,
    FolderPickResponse,
    SetupInstallRequest,
    SetupInstallResponse,
    SignInStartOut,
    StarterTrialActivateRequest,
    SupportReportOut,
    SupportReportRequest,
    UpdateCheckOut,
    UpdateInstallOut,
)
from kivora.services import auth as auth_service
from kivora.services import folders as folder_service
from kivora.services import settings as settings_service
from kivora.services import updater as updater_service

router = APIRouter()


def _config_validation_error(exc: ConfigValidationError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail={
            "code": "invalid_config",
            "message": "Some settings are out of range. Check the values and try again.",
            "errors": exc.errors,
        },
    )


@router.get("/config", response_model=ConfigOut)
def read_config(context: AppContext = Depends(get_context)) -> ConfigOut:
    return settings_service.config_out(context)


@router.put("/config", response_model=ConfigOut)
def write_config(
    update: ConfigUpdate, context: AppContext = Depends(get_context)
) -> ConfigOut:
    try:
        return settings_service.update_config(context, update)
    except ConfigValidationError as exc:
        raise _config_validation_error(exc) from exc
    except ConfigWriteError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "config_write_failed",
                "message": str(exc),
            },
        ) from exc


@router.put("/config/ai-key", response_model=ConfigOut)
def save_ai_key(
    payload: APIKeyUpdate, context: AppContext = Depends(get_context)
) -> ConfigOut:
    try:
        return settings_service.set_api_key(context, payload.api_key)
    except SecretStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "secret_store_failed", "message": str(exc)},
        ) from exc


@router.delete("/config/ai-key", response_model=ConfigOut, status_code=status.HTTP_200_OK)
def remove_ai_key(context: AppContext = Depends(get_context)) -> ConfigOut:
    try:
        return settings_service.clear_api_key(context)
    except SecretStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "secret_store_failed", "message": str(exc)},
        ) from exc


@router.post("/config/starter-trial", response_model=ConfigOut)
def activate_starter_trial(
    payload: StarterTrialActivateRequest,
    context: AppContext = Depends(get_context),
) -> ConfigOut:
    try:
        return settings_service.activate_starter_trial(context, payload)
    except ConfigValidationError as exc:
        raise _config_validation_error(exc) from exc
    except SecretStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "secret_store_failed", "message": str(exc)},
        ) from exc


@router.delete("/config/starter-trial", response_model=ConfigOut)
def revoke_starter_trial(
    context: AppContext = Depends(get_context),
) -> ConfigOut:
    try:
        return settings_service.revoke_starter_trial(context)
    except SecretStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "secret_store_failed", "message": str(exc)},
        ) from exc


@router.post("/ai/models/{model_id}/probe", response_model=AIModelProbeOut)
def probe_model(
    model_id: str, context: AppContext = Depends(get_context)
) -> AIModelProbeOut:
    return settings_service.probe_model(context, model_id)


@router.get("/ai/providers")
def list_ai_providers() -> list[dict]:
    return [
        {
            "id": key,
            "label": value["label"],
            "base_url": value["base_url"],
            "model": value["model"],
            "requires_key": value["requires_key"],
        }
        for key, value in PROVIDER_PRESETS.items()
    ]


@router.post("/ai/models", response_model=AIModelsResponse)
def list_models(
    payload: AIModelsRequest, context: AppContext = Depends(get_context)
) -> AIModelsResponse:
    try:
        return settings_service.list_models(context, payload)
    except ConfigValidationError as exc:
        raise _config_validation_error(exc) from exc
    except SecretStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "secret_store_failed", "message": str(exc)},
        ) from exc


@router.post("/ai/test", response_model=AITestResponse)
def test_ai(
    payload: AITestRequest | None = Body(default=None),
    context: AppContext = Depends(get_context),
) -> AITestResponse:
    try:
        return settings_service.test_ai(context, payload)
    except ConfigValidationError as exc:
        raise _config_validation_error(exc) from exc
    except SecretStoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "secret_store_failed", "message": str(exc)},
        ) from exc


@router.post("/setup/pick-folder", response_model=FolderPickResponse)
def pick_setup_folder(
    payload: FolderPickRequest | None = Body(default=None),
) -> FolderPickResponse:
    """Raise the OS folder dialog for the setup wizard (browser mode)."""
    try:
        chosen = folder_service.pick_folder(payload.initial_dir if payload else None)
    except folder_service.FolderPickerUnavailable as exc:
        return FolderPickResponse(supported=False, message=str(exc))
    if not chosen:
        return FolderPickResponse(cancelled=True)
    return FolderPickResponse(path=chosen)


@router.post("/setup/sign-in", response_model=SignInStartOut)
def start_sign_in(
    request: Request, context: AppContext = Depends(get_context)
) -> SignInStartOut:
    """Return where to sign in, opening the system browser in desktop mode.

    A packaged window must not navigate to the website: Google refuses OAuth
    inside embedded webviews and Clerk's fallback would leave the window on
    the marketing page. The browser returns to this server through the
    callback, and the wizard notices the activated trial by polling.
    """
    base = str(request.base_url).rstrip("/")
    desktop = bool(getattr(request.app.state, "desktop", False))
    callback = f"{base}/setup?step=1" + ("&desktop=1" if desktop else "")
    url = auth_service.build_auth_url(callback)
    if desktop:
        # Never navigate the packaged window: keep it on the wizard even when
        # no browser could be launched (the UI then offers the link to copy).
        return SignInStartOut(
            mode="external", url=url, browser_opened=auth_service.open_in_browser(url)
        )
    return SignInStartOut(mode="in_app", url=url)


@router.post("/setup/install", response_model=SetupInstallResponse)
def setup_install(
    payload: SetupInstallRequest,
    context: AppContext = Depends(get_context),
) -> SetupInstallResponse:
    try:
        return settings_service.run_setup_install(context, payload)
    except ConfigValidationError as exc:
        raise _config_validation_error(exc) from exc
    except ConfigWriteError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "config_write_failed",
                "message": str(exc),
            },
        ) from exc


@router.post(
    "/support/report",
    response_model=SupportReportOut,
    status_code=status.HTTP_201_CREATED,
)
def submit_support_report(
    payload: SupportReportRequest,
    context: AppContext = Depends(get_context),
) -> SupportReportOut:
    return settings_service.save_support_report(context, payload)


@router.post("/updates/check", response_model=UpdateCheckOut)
def check_updates() -> UpdateCheckOut:
    return settings_service.check_for_updates()


@router.post("/updates/install", response_model=UpdateInstallOut)
def install_update() -> UpdateInstallOut:
    """Download and apply the latest Windows release, then restart."""
    from kivora import __version__

    try:
        release = updater_service.install_update(current_version=__version__)
    except updater_service.UpdateUnsupported as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "update_unsupported", "message": str(exc)},
        ) from exc
    except updater_service.UpdateError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"code": "update_failed", "message": str(exc)},
        ) from exc
    return UpdateInstallOut(
        status="installing",
        version=release.version,
        message=(
            f"Installing Kivora {release.version}. Kivora will close and reopen "
            "on the new version."
        ),
    )
