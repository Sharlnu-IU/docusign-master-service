from __future__ import annotations

import logging
from typing import Any, Optional

import httpx

from app.clients.docusign_auth import DocuSignAuthClient
from app.config import Settings, get_settings
from app.resilience.rate_limiter import handle_rate_limit_response, with_rate_limit_retries
from app.resilience.retry import retry_call
from app.schemas import DocuSignCredentials

logger = logging.getLogger(__name__)


class DocuSignAPIClient:
    def __init__(
        self,
        auth_client: DocuSignAuthClient | None = None,
        settings: Settings | None = None,
        credentials: DocuSignCredentials | None = None,
    ):
        self.settings = settings or get_settings()
        self.auth = auth_client or DocuSignAuthClient(self.settings)
        self.credentials = credentials
        self._base_uri: str | None = None
        self._account_id: str | None = None
        self._token: str | None = None

    def _ensure_session(self) -> None:
        if self._token and self._base_uri and self._account_id:
            return
        self._token = self.auth.get_access_token(self.credentials)
        self._base_uri, self._account_id = self.auth.resolve_account_base_url(
            self._token, self.credentials
        )

    def _request(self, method: str, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._ensure_session()
        assert self._base_uri and self._account_id and self._token
        url = f"{self._base_uri}/restapi/v2.1/accounts/{self._account_id}{path}"

        def _do() -> dict[str, Any]:
            def _inner() -> dict[str, Any]:
                with httpx.Client(timeout=self.settings.docusign_http_timeout_seconds) as client:
                    resp = client.request(
                        method,
                        url,
                        params=params,
                        headers={"Authorization": f"Bearer {self._token}", "Accept": "application/json"},
                    )
                    handle_rate_limit_response(resp)
                    if resp.status_code >= 400:
                        resp.raise_for_status()
                    if resp.status_code == 204 or not resp.content:
                        return {}
                    return resp.json()

            return with_rate_limit_retries(_inner, op_label=f"docusign {method} {path}")

        return retry_call(_do, op_label=f"docusign {method} {path}")

    def list_envelopes(
        self,
        from_date: str,
        to_date: str,
        start_position: int = 0,
        count: int | None = None,
    ) -> dict[str, Any]:
        page_size = count or self.settings.docusign_default_page_size
        return self._request(
            "GET",
            "/envelopes",
            params={
                "from_date": from_date,
                "to_date": to_date,
                "start_position": start_position,
                "count": page_size,
                "include": "custom_fields,recipients,folders",
            },
        )

    def get_envelope_recipients(self, envelope_id: str) -> dict[str, Any]:
        return self._request("GET", f"/envelopes/{envelope_id}/recipients")

    def get_envelope_documents(self, envelope_id: str) -> dict[str, Any]:
        return self._request("GET", f"/envelopes/{envelope_id}/documents")

    def list_templates(self, start_position: int = 0, count: int | None = None) -> dict[str, Any]:
        page_size = count or self.settings.docusign_default_page_size
        return self._request(
            "GET",
            "/templates",
            params={"start_position": start_position, "count": page_size},
        )
