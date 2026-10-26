"""Permission policy and filesystem authorization for the agent (Spec §4).

Enforces three explicit mount namespaces:
1. /workspace       - Kivora-managed domain assets (notes, assignments, attachments, artifacts).
2. /scratch         - Private, disposable agent sandbox directory.
3. /external/<id>   - User-granted directory mounts with scoped permissions (READ or READ_WRITE).

Enforces path canonicalization, symlink escape prevention, TOCTOU mitigations,
denial of sensitive files (.env, .git, ssh keys), and default-deny outside grants.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from sqlalchemy import select

from kivora.core.context import AppContext
from kivora.models import PermissionGrant, utcnow

logger = logging.getLogger(__name__)

MAX_FILE_READ_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_FILE_WRITE_BYTES = 10 * 1024 * 1024  # 10 MB

SENSITIVE_PATTERNS = {
    ".env",
    ".git",
    ".ssh",
    ".aws",
    ".gnupg",
    "id_rsa",
    "id_ed25519",
    "credentials",
    "config.json",
    "kivora.db",
    "kivora.log",
    "agent-diagnostics.jsonl",
}

FORBIDDEN_SYSTEM_PREFIXES = (
    "/etc",
    "/sys",
    "/proc",
    "/dev",
    "/System",
    "/Library",
    "/private/etc",
    "/private/var/root",
    "/var/root",
)


class PolicyViolation(Exception):
    """Raised when an operation violates access policy."""

    def __init__(self, message: str, code: str = "tool_permission_denied") -> None:
        super().__init__(message)
        self.code = code


def _is_sensitive_path(path: Path) -> bool:
    for part in path.parts:
        lower_part = part.lower()
        if lower_part in SENSITIVE_PATTERNS or lower_part.startswith(".env"):
            return True
        if lower_part in (".ssh", ".aws", ".gnupg"):
            return True
    return False


def _is_forbidden_system_path(resolved: Path) -> bool:
    resolved_str = str(resolved)
    for prefix in FORBIDDEN_SYSTEM_PREFIXES:
        if resolved_str == prefix or resolved_str.startswith(f"{prefix}/"):
            return True
    return False


class PermissionPolicy:
    """Evaluates and enforces scoped filesystem grants and domain access."""

    def __init__(self, context: AppContext) -> None:
        self.context = context
        # Ensure scratch directory exists
        self.scratch_dir = self.context.paths.scratch
        self.scratch_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Grant lifecycle
    # ------------------------------------------------------------------

    def create_grant(
        self,
        target_path: str | Path,
        *,
        scope: str = "READ",
        label: str | None = None,
        grant_type: str = "folder",
        metadata: dict[str, Any] | None = None,
    ) -> PermissionGrant:
        """Create a new revocable filesystem or capability grant."""
        scope_upper = scope.upper()
        if scope_upper not in ("READ", "READ_WRITE"):
            raise ValueError(f"Scope must be READ or READ_WRITE, got '{scope}'")

        resolved = Path(target_path).expanduser().resolve()
        if not resolved.exists():
            raise FileNotFoundError(f"Path does not exist: {resolved}")
        if not resolved.is_dir():
            raise ValueError(f"Target path must be a directory: {resolved}")
        if _is_forbidden_system_path(resolved):
            raise PolicyViolation(
                f"Cannot grant access to protected system directory: {resolved}"
            )
        if _is_sensitive_path(resolved):
            raise PolicyViolation(
                f"Cannot grant access to sensitive directory: {resolved}"
            )

        with self.context.db.session() as session:
            grant = PermissionGrant(
                grant_type=grant_type,
                scope=scope_upper,
                target_path=str(resolved),
                label=label or resolved.name,
                metadata_json=metadata or {},
            )
            session.add(grant)
            session.commit()
            session.refresh(grant)
            return grant

    def revoke_grant(self, grant_id: str) -> bool:
        """Revoke a grant immediately."""
        with self.context.db.session() as session:
            grant = session.get(PermissionGrant, grant_id)
            if grant is None:
                return False
            grant.revoked_at = utcnow()
            session.commit()
            return True

    def get_grant(self, grant_id: str) -> PermissionGrant | None:
        """Retrieve an active grant by ID."""
        with self.context.db.session() as session:
            grant = session.get(PermissionGrant, grant_id)
            if grant is None:
                return None
            if grant.revoked_at is not None:
                return None
            if grant.expires_at is not None and grant.expires_at < utcnow():
                return None
            # Return detached model copy
            return PermissionGrant(
                id=grant.id,
                grant_type=grant.grant_type,
                scope=grant.scope,
                target_path=grant.target_path,
                label=grant.label,
                revoked_at=grant.revoked_at,
                expires_at=grant.expires_at,
                created_at=grant.created_at,
                updated_at=grant.updated_at,
                metadata_json=grant.metadata_json,
            )

    def list_active_grants(self) -> list[PermissionGrant]:
        """List all currently active grants."""
        with self.context.db.session() as session:
            now = utcnow()
            stmt = select(PermissionGrant).where(
                PermissionGrant.revoked_at.is_(None)
            )
            grants = session.scalars(stmt).all()
            return [
                PermissionGrant(
                    id=g.id,
                    grant_type=g.grant_type,
                    scope=g.scope,
                    target_path=g.target_path,
                    label=g.label,
                    revoked_at=g.revoked_at,
                    expires_at=g.expires_at,
                    created_at=g.created_at,
                    updated_at=g.updated_at,
                    metadata_json=g.metadata_json,
                )
                for g in grants
                if g.expires_at is None or g.expires_at >= now
            ]

    # ------------------------------------------------------------------
    # Path resolution and validation
    # ------------------------------------------------------------------

    def validate_and_resolve(
        self,
        virtual_path: str,
        *,
        mode: str = "r",
    ) -> tuple[str, Path | None, str]:
        """Validate and resolve a virtual path to a physical path or domain identifier.

        Returns:
            (namespace, physical_path, subpath)
            where namespace is 'workspace', 'scratch', or 'external'

        Raises:
            PolicyViolation: if access is not permitted or violates policy.
        """
        raw = (virtual_path or "").strip().replace("\\", "/")
        if not raw:
            raise PolicyViolation("Path cannot be empty.")

        # Normalize slashes
        clean = "/" + "/".join(part for part in raw.split("/") if part)
        parts = [p for p in clean.split("/") if p]
        if not parts:
            raise PolicyViolation("Path must point to a file or directory.")

        top = parts[0]
        if top not in ("workspace", "scratch", "external"):
            raise PolicyViolation(
                f"Path '{raw}' is outside permitted namespaces. "
                "Allowed namespaces are /workspace, /scratch, and /external/<grant-id>."
            )

        # Disallow directory traversal segments
        if any(part in ("..", ".") for part in parts):
            raise PolicyViolation("Directory traversal ('..' or '.') is forbidden.")

        subpath = "/".join(parts[1:])

        if top == "workspace":
            # Direct raw file writes to /workspace are forbidden (managed via domain services)
            if mode in ("w", "a", "x", "+"):
                raise PolicyViolation(
                    "Direct file writes to /workspace are forbidden. "
                    "Use domain tools (create_artifact, update_note) to create or edit items."
                )
            return "workspace", None, subpath

        if top == "scratch":
            # Scratch is bounded private workspace
            scratch_root = self.scratch_dir.resolve()
            if not subpath:
                return "scratch", scratch_root, ""
            target = (scratch_root / subpath).resolve()
            try:
                target.relative_to(scratch_root)
            except ValueError as exc:
                raise PolicyViolation(
                    f"Path escapes scratch sandbox: {raw}"
                ) from exc
            if _is_sensitive_path(target):
                raise PolicyViolation(
                    f"Access to sensitive file in scratch denied: {target.name}"
                )
            return "scratch", target, subpath

        if top == "external":
            if len(parts) < 2:
                raise PolicyViolation(
                    "External path must specify grant ID: /external/<grant-id>/..."
                )
            grant_id = parts[1]
            grant = self.get_grant(grant_id)
            if grant is None:
                raise PolicyViolation(
                    f"No active permission grant found for ID '{grant_id}'. "
                    "Use request_folder_access to ask the user for permission."
                )
            if mode in ("w", "a", "x", "+") and grant.scope != "READ_WRITE":
                raise PolicyViolation(
                    f"External grant '{grant_id}' ({grant.label}) has READ-only permission. "
                    "Write access is denied."
                )

            grant_root = Path(grant.target_path).resolve()
            if not grant_root.exists() or not grant_root.is_dir():
                raise PolicyViolation(
                    f"Granted directory no longer exists on disk: {grant.target_path}"
                )

            external_subpath = "/".join(parts[2:])
            if not external_subpath:
                target = grant_root
            else:
                target = (grant_root / external_subpath).resolve()

            try:
                target.relative_to(grant_root)
            except ValueError as exc:
                raise PolicyViolation(
                    f"Path escapes granted directory boundary: {raw}"
                ) from exc

            if _is_sensitive_path(target):
                raise PolicyViolation(
                    f"Access to sensitive file or pattern is forbidden: {target.name}"
                )
            if _is_forbidden_system_path(target):
                raise PolicyViolation(
                    f"Access to system path is forbidden: {target}"
                )

            return "external", target, external_subpath

        raise PolicyViolation(f"Unrecognized namespace: {top}")
