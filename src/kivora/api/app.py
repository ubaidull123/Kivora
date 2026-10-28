from __future__ import annotations

import logging
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from kivora import __version__
from kivora.api.routes import (
    agent_chat,
    agents,
    artifacts,
    assignments,
    attachments,
    audit,
    config,
    courses,
    dashboard,
    data,
    diagnostics,
    executions,
    health,
    notes,
    plans,
    search,
)
from kivora.core.context import AppContext
from kivora.services import data as data_service
from kivora.services.chat import ChatService

logger = logging.getLogger(__name__)

DEV_ORIGINS = [
    "http://127.0.0.1:5173",
    "http://localhost:5173",
]

# The API has no accounts: it is only safe because nothing but this computer's
# own Kivora window can talk to it. Requests are refused unless they address a
# loopback host (defeats DNS rebinding), and state-changing requests are
# refused when another website sent them (defeats cross-site request forgery).
LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "testserver"})
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
SANDBOX_WORKER_PATH = "/sandbox/worker.js"


def hostname_of(value: str) -> str:
    """Hostname from a Host header value or a URL, without port or brackets."""
    text = value.strip().lower()
    if "://" in text:
        text = text.split("://", 1)[1]
    text = text.split("/", 1)[0]
    if text.startswith("["):
        return text[1:].split("]", 1)[0]
    if text.count(":") > 1:
        return text
    return text.split(":", 1)[0]


def sandbox_worker_csp(origin: str) -> str:
    """The CSP for the code sandbox worker: compile WASM, talk to nothing.

    A worker's policy comes from its own script response, so this is what
    stops generated Python from reaching /api through ``js.fetch``.
    """
    return (
        "default-src 'none'; "
        f"script-src {origin}/pyodide/ {origin}/sandbox/ 'wasm-unsafe-eval'; "
        "connect-src 'none'; "
        "img-src 'none'; "
        "form-action 'none'; "
        "base-uri 'none'"
    )


def frontend_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "web"  # type: ignore[attr-defined]
    package_dir = Path(__file__).resolve().parents[1] / "web"
    if package_dir.is_dir():
        return package_dir
    return Path(__file__).resolve().parents[3] / "web" / "dist"


def create_app(
    context: AppContext,
    *,
    allowed_hosts: set[str] | frozenset[str] | None = None,
    desktop: bool = False,
) -> FastAPI:
    # The interactive API docs load scripts from a CDN, so they are a
    # developer tool and are not exposed in the packaged app.
    docs_enabled = not getattr(sys, "frozen", False)
    app = FastAPI(
        title="Kivora",
        version=__version__,
        docs_url="/api/docs" if docs_enabled else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs_enabled else None,
    )
    app.state.context = context
    # The packaged app opens sign-in in the system browser; the browser mode
    # navigates its own tab. Google refuses OAuth inside an embedded webview.
    app.state.desktop = desktop
    trusted_hosts = LOCAL_HOSTS | {item.lower() for item in (allowed_hosts or ())}
    try:
        data_service.maybe_auto_backup(context)
    except Exception:  # noqa: BLE001
        logger.exception("Automatic backup failed")
    try:
        ChatService(context).recover_interrupted_runs()
    except Exception:  # noqa: BLE001
        logger.exception("Could not recover interrupted Agent runs")

    @app.exception_handler(Exception)
    async def unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "detail": {
                    "code": "internal_error",
                    "message": (
                        "Something went wrong on our side. "
                        "The error was written to the local log."
                    ),
                }
            },
        )

    def _forbidden(message: str) -> JSONResponse:
        return JSONResponse(
            status_code=403,
            content={"detail": {"code": "forbidden_origin", "message": message}},
        )

    @app.middleware("http")
    async def local_only_guard(request: Request, call_next):  # noqa: ANN001
        host = request.headers.get("host", "")
        if hostname_of(host) not in trusted_hosts:
            return _forbidden("Kivora only answers requests addressed to this computer.")
        if request.method not in SAFE_METHODS:
            origin = request.headers.get("origin")
            if origin is not None and hostname_of(origin) not in trusted_hosts:
                return _forbidden("Cross-site requests are not allowed.")
            if request.headers.get("sec-fetch-site") == "cross-site":
                return _forbidden("Cross-site requests are not allowed.")
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=DEV_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):  # noqa: ANN001
        response = await call_next(request)
        path = request.url.path
        if path == SANDBOX_WORKER_PATH:
            origin = f"{request.url.scheme}://{request.headers.get('host', '')}"
            response.headers["Content-Security-Policy"] = sandbox_worker_csp(origin)
        script_src = "'self'"
        style_src = "'self' 'unsafe-inline'"
        if path == "/api/docs":
            # Swagger UI (developer builds only) comes from a CDN and uses
            # one inline bootstrap script. No other page may.
            script_src += " https://cdn.jsdelivr.net 'unsafe-inline'"
            style_src += " https://cdn.jsdelivr.net"
        response.headers.setdefault(
            "Content-Security-Policy",
            (
                "default-src 'self'; "
                f"script-src {script_src} https://challenges.cloudflare.com; "
                "worker-src 'self'; "
                f"style-src {style_src}; "
                "img-src 'self' data: blob:; "
                "font-src 'self' data:; "
                "connect-src 'self' https://challenges.cloudflare.com https://*.workers.dev; "
                "frame-src 'self' blob: data: https://challenges.cloudflare.com; "
                "object-src 'none'; "
                "base-uri 'none'; "
                "form-action 'self'; "
                "frame-ancestors 'self'"
            ),
        )
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        return response

    app.include_router(health.router, prefix="/api", tags=["health"])
    app.include_router(config.router, prefix="/api", tags=["config"])
    app.include_router(courses.router, prefix="/api", tags=["courses"])
    app.include_router(assignments.router, prefix="/api", tags=["assignments"])
    app.include_router(dashboard.router, prefix="/api", tags=["dashboard"])
    app.include_router(notes.router, prefix="/api", tags=["notes"])
    app.include_router(attachments.router, prefix="/api", tags=["attachments"])
    app.include_router(search.router, prefix="/api", tags=["search"])
    app.include_router(agents.router, prefix="/api", tags=["agents"])
    app.include_router(agent_chat.router, prefix="/api", tags=["agent"])
    app.include_router(plans.router, prefix="/api", tags=["plans"])
    app.include_router(executions.router, prefix="/api", tags=["executions"])
    app.include_router(artifacts.router, prefix="/api", tags=["artifacts"])
    app.include_router(audit.router, prefix="/api", tags=["audit"])
    app.include_router(data.router, prefix="/api", tags=["data"])
    app.include_router(diagnostics.router, prefix="/api", tags=["diagnostics"])

    @app.get("/api", include_in_schema=False)
    def api_root() -> dict[str, str]:
        return {"name": "Kivora", "version": __version__}

    dist = frontend_dir()
    index = dist / "index.html"
    if index.exists():
        assets = dist / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found")
            candidate = (dist / full_path).resolve()
            if candidate.is_file() and candidate.is_relative_to(dist.resolve()):
                return FileResponse(candidate)
            return FileResponse(index)
    else:

        @app.get("/", include_in_schema=False)
        def dev_placeholder() -> HTMLResponse:
            return HTMLResponse(
                "<!doctype html><html><head><title>Kivora</title></head>"
                "<body style='font-family: system-ui; padding: 40px; max-width: 640px'>"
                "<h1>Kivora backend is running</h1>"
                "<p>The React frontend is not built yet.</p>"
                "<p>Run <code>pnpm dev</code> and open "
                "<a href='http://127.0.0.1:5173'>http://127.0.0.1:5173</a>.</p>"
                "<p>API health: <a href='/api/health'>/api/health</a></p>"
                "</body></html>"
            )

    logger.info("Kivora API ready at %s", context.paths.root)
    return app
