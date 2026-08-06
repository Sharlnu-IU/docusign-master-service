from __future__ import annotations

import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.clients.docusign_api import DocuSignAPIClient
from app.clients.docusign_auth import DocuSignAuthClient
from app.config import get_settings
from app.db.models import CheckpointStage, JobStatus
from app.db.session import SessionLocal
from app.resilience.dlq import write_to_dlq
from app.schemas import DocuSignCredentials, ScanStartRequest
from app.services.job_service import JobService

logger = logging.getLogger(__name__)


class ExtractionService:
    def __init__(self, db: Session):
        self.db = db
        self.jobs = JobService(db)
        self.settings = get_settings()

    def start_scan(self, request: ScanStartRequest) -> dict[str, Any]:
        creds = request.credentials
        config = {
            "page_size": request.page_size or self.settings.docusign_default_page_size,
            "include_templates": request.include_templates,
            "has_inline_credentials": creds is not None,
        }
        # Never persist private key material
        if creds:
            config["credential_refs"] = {
                "integration_key_set": bool(creds.integration_key),
                "user_id_set": bool(creds.user_id),
                "private_key_path": creds.private_key_path,
                "account_id": creds.account_id,
                "auth_server": creds.auth_server,
            }
        job = self.jobs.create_job(
            organization_id=request.organization_id,
            request_config=config,
            date_range_from=request.date_range_from,
            date_range_to=request.date_range_to,
        )
        # Store ephemeral credentials path info only; actual key read from env/path at runtime
        if creds and creds.private_key:
            # Write temp encrypted-less local file under scan dir is avoided; require path or env
            pass
        return {"scan_id": job.scan_id, "status": job.status.value}

    def get_scan_status(self, scan_id: str) -> dict[str, Any]:
        job = self.jobs.get_job(scan_id)
        if not job:
            raise LookupError(scan_id)
        return self.jobs.to_status_dict(job)

    def cancel_scan(self, scan_id: str) -> dict[str, Any]:
        job = self.jobs.cancel_job(scan_id)
        return self.jobs.to_status_dict(job)

    def resume_scan(self, scan_id: str) -> dict[str, Any]:
        job = self.jobs.get_job(scan_id)
        if not job:
            raise LookupError(scan_id)
        if job.status not in {JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.CRASHED}:
            raise ValueError(f"Cannot resume job in status {job.status.value}")
        self.jobs.update_job_status(scan_id, JobStatus.PENDING)
        return self.jobs.to_status_dict(job)

    def remove_scan(self, scan_id: str) -> None:
        job = self.jobs.get_job(scan_id)
        if not job:
            raise LookupError(scan_id)
        if job.status in {
            JobStatus.FETCHING_ENVELOPES,
            JobStatus.FETCHING_DETAILS,
            JobStatus.NORMALIZING,
            JobStatus.UPLOADING_TO_MINIO,
        }:
            raise ValueError("Cannot remove an active scan")
        scan_dir = Path(self.settings.scan_data_dir) / scan_id
        if scan_dir.exists():
            shutil.rmtree(scan_dir, ignore_errors=True)
        self.db.delete(job)
        self.db.commit()

    def get_scan_statistics(self) -> dict[str, int]:
        return self.jobs.statistics()

    def list_scans(self, organization_id: str | None, page: int, page_size: int) -> tuple[list[dict], int]:
        jobs, total = self.jobs.list_jobs(organization_id, page, page_size)
        return [self.jobs.to_status_dict(j) for j in jobs], total

    def _credentials_from_job(self, job_config: dict[str, Any]) -> DocuSignCredentials | None:
        refs = job_config.get("credential_refs")
        if not refs:
            return None
        return DocuSignCredentials(
            integration_key=self.settings.docusign_integration_key,
            user_id=self.settings.docusign_user_id,
            private_key_path=refs.get("private_key_path") or self.settings.docusign_private_key_path,
            account_id=refs.get("account_id") or self.settings.docusign_account_id or None,
            auth_server=refs.get("auth_server") or self.settings.docusign_auth_server,
        )

    def execute_scan(self, scan_id: str, credentials: DocuSignCredentials | None = None) -> None:
        """Run extraction in a dedicated DB session (for background tasks)."""
        db = SessionLocal()
        try:
            jobs = JobService(db)
            job = jobs.get_job(scan_id)
            if not job:
                return
            if job.status == JobStatus.CANCELLED:
                return

            creds = credentials or self._credentials_from_job(job.request_config or {})
            api = DocuSignAPIClient(DocuSignAuthClient(), credentials=creds)
            scan_dir = Path(self.settings.scan_data_dir) / scan_id
            raw_dir = scan_dir / "raw"
            raw_dir.mkdir(parents=True, exist_ok=True)

            page_size = (job.request_config or {}).get("page_size") or self.settings.docusign_default_page_size
            from_date = job.date_range_from.isoformat() if job.date_range_from else ""
            to_date = job.date_range_to.isoformat() if job.date_range_to else ""

            # --- envelopes ---
            jobs.update_job_status(scan_id, JobStatus.FETCHING_ENVELOPES)
            env_cp = jobs.get_latest_checkpoint(scan_id, CheckpointStage.ENVELOPES)
            start_position = int(env_cp.cursor_position) if env_cp and env_cp.cursor_position else 0
            envelopes: list[dict[str, Any]] = []
            env_file = raw_dir / "envelopes.json"
            if env_file.exists():
                envelopes = json.loads(env_file.read_text(encoding="utf-8"))

            while True:
                job = jobs.get_job(scan_id)
                if job and job.status == JobStatus.CANCELLED:
                    return
                try:
                    page = api.list_envelopes(from_date, to_date, start_position=start_position, count=page_size)
                except Exception as exc:  # noqa: BLE001
                    write_to_dlq(
                        db,
                        target_service="docusign",
                        operation="list_envelopes",
                        payload={"from_date": from_date, "to_date": to_date, "start_position": start_position},
                        attempts=self.settings.external_call_max_retries,
                        error=str(exc),
                        organization_id=job.organization_id if job else None,
                        scan_id=scan_id,
                    )
                    jobs.fail_job(scan_id, str(exc))
                    return

                batch = page.get("envelopes") or []
                envelopes.extend(batch)
                env_file.write_text(json.dumps(envelopes, default=str), encoding="utf-8")
                result_set = page.get("resultSetSize") or len(batch)
                total_set = page.get("totalSetSize")
                next_uri = page.get("nextUri")
                start_position = start_position + int(result_set)
                jobs.save_checkpoint(
                    scan_id,
                    CheckpointStage.ENVELOPES,
                    str(start_position),
                    len(envelopes),
                )
                jobs.update_heartbeat(scan_id)
                if not batch or not next_uri:
                    if total_set is not None and start_position >= int(total_set):
                        break
                    if not batch:
                        break
                    if not next_uri:
                        break

            # --- details ---
            jobs.update_job_status(scan_id, JobStatus.FETCHING_DETAILS)
            details_cp = jobs.get_latest_checkpoint(scan_id, CheckpointStage.DETAILS)
            done_ids = set((details_cp.extra or {}).get("completed_envelope_ids", []) if details_cp else [])
            recipients: list[dict[str, Any]] = []
            documents: list[dict[str, Any]] = []
            recip_file = raw_dir / "recipients.json"
            docs_file = raw_dir / "documents.json"
            if recip_file.exists():
                recipients = json.loads(recip_file.read_text(encoding="utf-8"))
            if docs_file.exists():
                documents = json.loads(docs_file.read_text(encoding="utf-8"))

            for env in envelopes:
                env_id = env.get("envelopeId")
                if not env_id or env_id in done_ids:
                    continue
                job = jobs.get_job(scan_id)
                if job and job.status == JobStatus.CANCELLED:
                    return
                try:
                    recip = api.get_envelope_recipients(env_id)
                    docs = api.get_envelope_documents(env_id)
                except Exception as exc:  # noqa: BLE001
                    write_to_dlq(
                        db,
                        target_service="docusign",
                        operation="envelope_details",
                        payload={"envelope_id": env_id},
                        attempts=self.settings.external_call_max_retries,
                        error=str(exc),
                        organization_id=job.organization_id if job else None,
                        scan_id=scan_id,
                    )
                    jobs.fail_job(scan_id, str(exc))
                    return
                recip["envelopeId"] = env_id
                docs["envelopeId"] = env_id
                recipients.append(recip)
                documents.append(docs)
                done_ids.add(env_id)
                recip_file.write_text(json.dumps(recipients, default=str), encoding="utf-8")
                docs_file.write_text(json.dumps(documents, default=str), encoding="utf-8")
                jobs.save_checkpoint(
                    scan_id,
                    CheckpointStage.DETAILS,
                    env_id,
                    len(done_ids),
                    extra={"completed_envelope_ids": list(done_ids)},
                )
                jobs.update_heartbeat(scan_id)

            # --- templates ---
            templates: list[dict[str, Any]] = []
            if (job.request_config or {}).get("include_templates", True):
                tmpl_file = raw_dir / "templates.json"
                jobs.update_job_status(scan_id, JobStatus.FETCHING_DETAILS)
                tmpl_cp = jobs.get_latest_checkpoint(scan_id, CheckpointStage.TEMPLATES)
                t_pos = int(tmpl_cp.cursor_position) if tmpl_cp and tmpl_cp.cursor_position else 0
                if tmpl_file.exists():
                    templates = json.loads(tmpl_file.read_text(encoding="utf-8"))
                while True:
                    job = jobs.get_job(scan_id)
                    if job and job.status == JobStatus.CANCELLED:
                        return
                    try:
                        page = api.list_templates(start_position=t_pos, count=page_size)
                    except Exception as exc:  # noqa: BLE001
                        write_to_dlq(
                            db,
                            target_service="docusign",
                            operation="list_templates",
                            payload={"start_position": t_pos},
                            attempts=self.settings.external_call_max_retries,
                            error=str(exc),
                            organization_id=job.organization_id if job else None,
                            scan_id=scan_id,
                        )
                        jobs.fail_job(scan_id, str(exc))
                        return
                    batch = page.get("envelopeTemplates") or page.get("templates") or []
                    templates.extend(batch)
                    tmpl_file.write_text(json.dumps(templates, default=str), encoding="utf-8")
                    result_set = page.get("resultSetSize") or len(batch)
                    next_uri = page.get("nextUri")
                    t_pos = t_pos + int(result_set)
                    jobs.save_checkpoint(scan_id, CheckpointStage.TEMPLATES, str(t_pos), len(templates))
                    jobs.update_heartbeat(scan_id)
                    if not batch or not next_uri:
                        break

            stats = {
                "envelopes": len(envelopes),
                "recipients": len(recipients),
                "documents": len(documents),
                "templates": len(templates),
            }
            job = jobs.get_job(scan_id)
            if job:
                job.entity_record_counts = stats
                job.updated_at = datetime.now(timezone.utc)
                db.commit()
            # Leave job ready for normalization; mark fetching complete by setting PENDING-like intermediate
            # Use FETCHING_DETAILS complete → caller/normalize can proceed. Mark as still not COMPLETED.
            # Convention: after fetch, status stays at FETCHING_DETAILS until normalize starts,
            # or we set a soft state. DESIGN goes to NORMALIZING next. Keep as FETCHING_DETAILS done
            # by moving heartbeat and leaving status; extraction_service marks ready via counts.
            # Set status back to a clear "fetched" by using PENDING? Better: leave COMPLETED only after upload.
            # After fetch only, set status to FETCHING_DETAILS finished — use a custom approach:
            jobs.update_job_status(scan_id, JobStatus.PENDING)
            # Actually after successful fetch awaiting normalize, use COMPLETED only at end.
            # Re-read DESIGN: after fetch → NORMALIZING. If normalize is separate endpoint,
            # park job as FETCHING_DETAILS completed. We'll set status to PENDING with note —
            # cleaner: set FAILED-free and use FETCHING_DETAILS as last fetch state then allow normalize.
            jobs.update_job_status(scan_id, JobStatus.FETCHING_DETAILS)
            logger.info("Scan %s fetch complete: %s", scan_id, stats)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Scan %s failed", scan_id)
            try:
                JobService(db).fail_job(scan_id, str(exc))
            except Exception:  # noqa: BLE001
                pass
        finally:
            db.close()
