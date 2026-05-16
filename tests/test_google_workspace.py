"""
Unit tests for Google Workspace Admin SDK wrapper.
"""
import pytest
from unittest.mock import patch, MagicMock

from production.integrations.google_workspace import GoogleWorkspaceAdmin


class TestGoogleWorkspaceAdmin:
    def test_create_user(self):
        admin = GoogleWorkspaceAdmin()
        mock_directory = MagicMock()
        mock_directory.users().insert().execute.return_value = {
            "primaryEmail": "john@example.com",
            "name": {"givenName": "John", "familyName": "Doe"},
        }
        admin._directory = mock_directory

        result = admin.create_user(
            first_name="John",
            last_name="Doe",
            email="john@example.com",
            password="TempPass123!",
            org_unit="/Engineering",
        )
        assert result["primaryEmail"] == "john@example.com"
        mock_directory.users().insert.assert_called_once()
        call_body = mock_directory.users().insert.call_args[1]["body"]
        assert call_body["changePasswordAtNextLogin"] is True
        assert call_body["orgUnitPath"] == "/Engineering"

    def test_update_user_password(self):
        admin = GoogleWorkspaceAdmin()
        mock_directory = MagicMock()
        mock_directory.users().patch().execute.return_value = {
            "primaryEmail": "john@example.com",
        }
        admin._directory = mock_directory

        result = admin.update_user_password("john@example.com", "NewPass456!")
        assert result["primaryEmail"] == "john@example.com"
        mock_directory.users().patch.assert_called_once()
        call_body = mock_directory.users().patch.call_args[1]["body"]
        assert call_body["password"] == "NewPass456!"
        assert call_body["changePasswordAtNextLogin"] is False

    def test_suspend_user(self):
        admin = GoogleWorkspaceAdmin()
        mock_directory = MagicMock()
        mock_directory.users().patch().execute.return_value = {
            "primaryEmail": "john@example.com",
            "suspended": True,
        }
        admin._directory = mock_directory

        result = admin.suspend_user("john@example.com")
        assert result["suspended"] is True
        mock_directory.users().patch.assert_called_once()
        call_body = mock_directory.users().patch.call_args[1]["body"]
        assert call_body["suspended"] is True

    def test_get_user_found(self):
        admin = GoogleWorkspaceAdmin()
        mock_directory = MagicMock()
        mock_directory.users().get().execute.return_value = {
            "primaryEmail": "john@example.com",
            "name": {"givenName": "John", "familyName": "Doe"},
        }
        admin._directory = mock_directory

        result = admin.get_user("john@example.com")
        assert result["primaryEmail"] == "john@example.com"

    def test_get_user_not_found(self):
        admin = GoogleWorkspaceAdmin()
        mock_directory = MagicMock()
        from googleapiclient.errors import HttpError
        mock_directory.users().get().execute.side_effect = HttpError(
            resp=MagicMock(status=404), content=b"Not Found"
        )
        admin._directory = mock_directory

        result = admin.get_user("nonexistent@example.com")
        assert result is None
