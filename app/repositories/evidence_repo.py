"""Repositório para upload e consulta de evidências no Supabase Storage e tabela evidencias."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from supabase import Client

from app.services.media_validation import validate_evidence_image
from app.services.qa_logic import sanitize_filename, validate_non_empty
from app.supabase_client import execute_query


def fetch_evidences(client: Client, exec_id: int) -> list[dict[str, Any]]:
    """Lista evidências (caminho e test_id) do ciclo ativo."""

    def _fetch() -> list[dict[str, Any]]:
        resp = (
            client.table("evidencias")
            .select("caminho, test_id")
            .eq("exec_id", exec_id)
            .order("id", desc=False)
            .execute()
        )
        return resp.data or []

    return execute_query("carregar evidências", _fetch)


def upload_and_link_evidence(
    client: Client,
    exec_id: int,
    test_id: str,
    filename: str,
    content: bytes,
    content_type: str | None = None,
) -> str:
    """Valida imagem/MIME, envia ao bucket 'evidencias' e grava vínculo na tabela evidencias."""
    clean_test_id = validate_non_empty(test_id, "ID do Teste")
    canonical_mime = validate_evidence_image(
        filename=filename,
        content=content,
        content_type=content_type,
    )

    safe_name = sanitize_filename(filename)
    file_path = f"{exec_id}/{clean_test_id}_{safe_name}"
    file_options: dict[str, str] = {"upsert": "true", "content-type": canonical_mime}

    def _upload_and_insert() -> str:
        storage_bucket = client.storage.from_("evidencias")
        storage_bucket.upload(file_path, content, file_options)
        public_url = storage_bucket.get_public_url(file_path)
        client.table("evidencias").insert(
            {
                "exec_id": exec_id,
                "test_id": clean_test_id,
                "caminho": public_url,
                "data": datetime.now().strftime("%Y-%m-%d"),
            }
        ).execute()
        return public_url

    return execute_query("enviar e vincular evidência", _upload_and_insert)
