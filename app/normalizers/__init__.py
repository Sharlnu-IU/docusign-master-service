from __future__ import annotations

from typing import Any, Protocol


class Normalizer(Protocol):
    def normalize(self, records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        ...


class EnvelopeNormalizer:
    def normalize(self, records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        rows: list[dict[str, Any]] = []
        for env in records:
            rows.append(
                {
                    "envelope_id": env.get("envelopeId"),
                    "status": env.get("status"),
                    "email_subject": env.get("emailSubject"),
                    "created_date_time": env.get("createdDateTime"),
                    "sent_date_time": env.get("sentDateTime"),
                    "completed_date_time": env.get("completedDateTime"),
                    "status_changed_date_time": env.get("statusChangedDateTime"),
                    "sender_name": (env.get("sender") or {}).get("userName"),
                    "sender_email": (env.get("sender") or {}).get("email"),
                    "sender_user_id": (env.get("sender") or {}).get("userId"),
                    "custom_fields": env.get("customFields"),
                    "raw": env,
                }
            )
        return {"envelopes": rows}


class RecipientNormalizer:
    def normalize(self, records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        rows: list[dict[str, Any]] = []
        for block in records:
            envelope_id = block.get("envelopeId")
            for role_key in (
                "signers",
                "agents",
                "editors",
                "intermediaries",
                "carbonCopies",
                "certifiedDeliveries",
                "inPersonSigners",
                "seals",
                "witnesses",
                "notaries",
            ):
                for recip in block.get(role_key) or []:
                    rows.append(
                        {
                            "envelope_id": envelope_id,
                            "recipient_id": recip.get("recipientId"),
                            "recipient_type": role_key,
                            "role_name": recip.get("roleName"),
                            "name": recip.get("name"),
                            "email": recip.get("email"),
                            "status": recip.get("status"),
                            "signed_date_time": recip.get("signedDateTime"),
                            "delivered_date_time": recip.get("deliveredDateTime"),
                            "routing_order": recip.get("routingOrder"),
                        }
                    )
        return {"recipients": rows}


class DocumentNormalizer:
    def normalize(self, records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        rows: list[dict[str, Any]] = []
        for block in records:
            envelope_id = block.get("envelopeId")
            for doc in block.get("envelopeDocuments") or []:
                rows.append(
                    {
                        "envelope_id": envelope_id,
                        "document_id": doc.get("documentId"),
                        "name": doc.get("name"),
                        "type": doc.get("type"),
                        "uri": doc.get("uri"),
                        "order": doc.get("order"),
                        "pages": doc.get("pages"),
                    }
                )
        return {"documents": rows}


class TemplateNormalizer:
    def normalize(self, records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        rows: list[dict[str, Any]] = []
        for tmpl in records:
            rows.append(
                {
                    "template_id": tmpl.get("templateId"),
                    "name": tmpl.get("name"),
                    "description": tmpl.get("description"),
                    "created": tmpl.get("created"),
                    "last_modified": tmpl.get("lastModified"),
                    "shared": tmpl.get("shared"),
                    "status": tmpl.get("status"),
                    "email_subject": tmpl.get("emailSubject"),
                }
            )
        return {"templates": rows}


SUPPORTED_OBJECTS = {
    "envelopes": {"normalizer": "EnvelopeNormalizer", "tables": ["envelopes"]},
    "recipients": {"normalizer": "RecipientNormalizer", "tables": ["recipients"]},
    "documents": {"normalizer": "DocumentNormalizer", "tables": ["documents"]},
    "templates": {"normalizer": "TemplateNormalizer", "tables": ["templates"]},
}
