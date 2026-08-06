from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import httpx
import jwt

from app.config import Settings, get_settings
from app.resilience.retry import retry_call
from app.schemas import DocuSignCredentials

logger = logging.getLogger(__name__)


@dataclass
class TokenBundle:
    access_token: str
    expires_at: float
    account_id: str
    base_uri: str


class DocuSignAuthClient:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._cache: dict[str, TokenBundle] = {}

    def _load_private_key(self, credentials: DocuSignCredentials | None = None) -> str:
        if credentials and credentials.private_key:
            return credentials.private_key
        path = (credentials.private_key_path if credentials and credentials.private_key_path else None) or (
            self.settings.docusign_private_key_path
        )
        return Path(path).read_text(encoding="utf-8")

    def _integration_key(self, credentials: DocuSignCredentials | None) -> str:
        return (credentials.integration_key if credentials else None) or self.settings.docusign_integration_key

    def _user_id(self, credentials: DocuSignCredentials | None) -> str:
        return (credentials.user_id if credentials else None) or self.settings.docusign_user_id

    def _auth_server(self, credentials: DocuSignCredentials | None) -> str:
        return (
            (credentials.auth_server if credentials and credentials.auth_server else None)
            or self.settings.docusign_auth_server
        )

    def get_access_token(self, credentials: DocuSignCredentials | None = None) -> str:
        bundle = self._ensure_token(credentials)
        return bundle.access_token

    def resolve_account_base_url(
        self, access_token: str | None = None, credentials: DocuSignCredentials | None = None
    ) -> tuple[str, str]:
        bundle = self._ensure_token(credentials, access_token=access_token)
        return bundle.base_uri, bundle.account_id

    def validate_credentials(self, credentials: DocuSignCredentials) -> dict[str, Any]:
        token = self.get_access_token(credentials)
        base_uri, account_id = self.resolve_account_base_url(token, credentials)
        return {
            "valid": True,
            "account_id": account_id,
            "base_uri": base_uri,
        }

    def _ensure_token(
        self, credentials: DocuSignCredentials | None = None, access_token: str | None = None
    ) -> TokenBundle:
        cache_key = self._user_id(credentials)
        cached = self._cache.get(cache_key)
        if cached and cached.expires_at > time.time() + 60 and (not access_token or access_token == cached.access_token):
            return cached

        if access_token and cached and access_token == cached.access_token:
            return cached

        token = access_token or self._request_jwt_token(credentials)
        account_id, base_uri = self._userinfo(token, credentials)
        preferred = (credentials.account_id if credentials else None) or self.settings.docusign_account_id
        if preferred and preferred != account_id:
            # Prefer configured account when present in userinfo accounts list handled in _userinfo
            pass
        bundle = TokenBundle(
            access_token=token,
            expires_at=time.time() + 3500,
            account_id=account_id,
            base_uri=base_uri,
        )
        self._cache[cache_key] = bundle
        return bundle

    def _request_jwt_token(self, credentials: DocuSignCredentials | None) -> str:
        auth_server = self._auth_server(credentials)
        integration_key = self._integration_key(credentials)
        user_id = self._user_id(credentials)
        private_key = self._load_private_key(credentials)
        now = int(time.time())
        assertion = jwt.encode(
            {
                "iss": integration_key,
                "sub": user_id,
                "aud": auth_server,
                "iat": now,
                "exp": now + 3600,
                "scope": "signature impersonation",
            },
            private_key,
            algorithm="RS256",
        )

        def _call() -> str:
            with httpx.Client(timeout=self.settings.docusign_http_timeout_seconds) as client:
                resp = client.post(
                    f"https://{auth_server}/oauth/token",
                    data={
                        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                        "assertion": assertion,
                    },
                )
                if resp.status_code >= 400:
                    detail = resp.text
                    raise httpx.HTTPStatusError(
                        f"JWT token request failed: {detail}",
                        request=resp.request,
                        response=resp,
                    )
                return resp.json()["access_token"]

        return retry_call(_call, op_label="docusign_jwt_token")

    def _userinfo(
        self, access_token: str, credentials: DocuSignCredentials | None
    ) -> tuple[str, str]:
        auth_server = self._auth_server(credentials)
        preferred = (credentials.account_id if credentials else None) or self.settings.docusign_account_id

        def _call() -> tuple[str, str]:
            with httpx.Client(timeout=self.settings.docusign_http_timeout_seconds) as client:
                resp = client.get(
                    f"https://{auth_server}/oauth/userinfo",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                resp.raise_for_status()
                data = resp.json()
                accounts = data.get("accounts") or []
                if not accounts:
                    raise RuntimeError("No DocuSign accounts returned from userinfo")
                selected = None
                if preferred:
                    selected = next((a for a in accounts if a.get("account_id") == preferred), None)
                if selected is None:
                    selected = next((a for a in accounts if a.get("is_default")), accounts[0])
                account_id = selected["account_id"]
                base_uri = selected["base_uri"].rstrip("/")
                return account_id, base_uri

        return retry_call(_call, op_label="docusign_userinfo")
