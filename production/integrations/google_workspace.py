"""Google Workspace Admin SDK wrapper for employee management."""
from __future__ import annotations

import structlog
from typing import Any, Dict, Optional

log = structlog.get_logger(__name__)


class GoogleWorkspaceAdmin:
    """Manages Google Workspace users via the Admin Directory API."""

    def __init__(self):
        self._directory = None

    def _get_credentials(self):
        from google.oauth2 import service_account
        from production.config import get_settings

        settings = get_settings()
        SCOPES = [
            "https://www.googleapis.com/auth/admin.directory.user",
        ]

        creds = service_account.Credentials.from_service_account_file(
            settings.google_workspace_service_account_file,
            scopes=SCOPES,
        )

        if settings.google_workspace_admin_email:
            creds = creds.with_subject(settings.google_workspace_admin_email)

        return creds

    def _get_directory_service(self):
        from googleapiclient.discovery import build

        if self._directory is None:
            creds = self._get_credentials()
            self._directory = build("admin", "directory_v1", credentials=creds)
        return self._directory

    def create_user(
        self,
        first_name: str,
        last_name: str,
        email: str,
        password: str,
        org_unit: Optional[str] = None,
    ) -> Dict[str, Any]:
        directory = self._get_directory_service()

        user_body: Dict[str, Any] = {
            "name": {
                "givenName": first_name,
                "familyName": last_name,
            },
            "primaryEmail": email,
            "password": password,
            "changePasswordAtNextLogin": True,
        }

        if org_unit:
            user_body["orgUnitPath"] = org_unit

        try:
            result = directory.users().insert(body=user_body).execute()
            log.info("workspace_user_created", email=email)
            return result
        except Exception as exc:
            log.error("workspace_user_create_failed", email=email, error=str(exc))
            raise

    def update_user_password(self, email: str, new_password: str) -> Dict[str, Any]:
        directory = self._get_directory_service()

        try:
            result = directory.users().patch(
                userKey=email,
                body={"password": new_password, "changePasswordAtNextLogin": False},
            ).execute()
            log.info("workspace_password_updated", email=email)
            return result
        except Exception as exc:
            log.error("workspace_password_update_failed", email=email, error=str(exc))
            raise

    def suspend_user(self, email: str) -> Dict[str, Any]:
        directory = self._get_directory_service()

        try:
            result = directory.users().patch(
                userKey=email,
                body={"suspended": True},
            ).execute()
            log.info("workspace_user_suspended", email=email)
            return result
        except Exception as exc:
            log.error("workspace_user_suspend_failed", email=email, error=str(exc))
            raise

    def get_user(self, email: str) -> Optional[Dict[str, Any]]:
        directory = self._get_directory_service()

        try:
            result = directory.users().get(userKey=email).execute()
            return result
        except Exception as exc:
            log.warning("workspace_user_not_found", email=email, error=str(exc))
            return None
