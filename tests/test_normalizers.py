from app.normalizers import (
    DocumentNormalizer,
    EnvelopeNormalizer,
    RecipientNormalizer,
    TemplateNormalizer,
)


def test_envelope_normalizer():
    raw = [
        {
            "envelopeId": "e1",
            "status": "completed",
            "emailSubject": "Hello",
            "sender": {"userName": "A", "email": "a@x.com", "userId": "u1"},
        }
    ]
    out = EnvelopeNormalizer().normalize(raw)
    assert "envelopes" in out
    assert out["envelopes"][0]["envelope_id"] == "e1"
    assert out["envelopes"][0]["sender_email"] == "a@x.com"


def test_recipient_normalizer():
    raw = [
        {
            "envelopeId": "e1",
            "signers": [
                {
                    "recipientId": "1",
                    "name": "Bob",
                    "email": "b@x.com",
                    "status": "completed",
                    "routingOrder": "1",
                }
            ],
            "carbonCopies": [{"recipientId": "2", "name": "CC", "email": "c@x.com", "status": "created"}],
        }
    ]
    out = RecipientNormalizer().normalize(raw)
    assert len(out["recipients"]) == 2
    types = {r["recipient_type"] for r in out["recipients"]}
    assert "signers" in types
    assert "carbonCopies" in types


def test_document_normalizer():
    raw = [
        {
            "envelopeId": "e1",
            "envelopeDocuments": [{"documentId": "1", "name": "Contract.pdf", "type": "content"}],
        }
    ]
    out = DocumentNormalizer().normalize(raw)
    assert out["documents"][0]["name"] == "Contract.pdf"


def test_template_normalizer():
    raw = [{"templateId": "t1", "name": "NDA", "shared": "true"}]
    out = TemplateNormalizer().normalize(raw)
    assert out["templates"][0]["template_id"] == "t1"
