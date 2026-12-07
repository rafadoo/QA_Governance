"""Repositório para upload e consulta de evidências no Supabase Storage e tabela evidencias."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

import requests
from supabase import Client

from app.services.media_validation import validate_evidence_image
from app.services.qa_logic import sanitize_filename, validate_non_empty
from app.supabase_client import execute_query


def fetch_evidences(client: Client, exec_id: int) -> list[dict[str, Any]]:
    """Lista evidências (id, exec_id, test_id, caminho, data) do ciclo ativo."""

    def _fetch() -> list[dict[str, Any]]:
        resp = (
            client.table("evidencias")
            .select("id, exec_id, test_id, caminho, data")
            .eq("exec_id", exec_id)
            .order("id", desc=False)
            .execute()
        )
        return resp.data or []

    return execute_query("carregar evidências", _fetch)


def fetch_evidence_image_bytes(
    url: str,
    *,
    http_get: Callable[..., Any] = requests.get,
    timeout: int = 10,
) -> tuple[bytes, str]:
    """Baixa bytes de uma evidência e valida integridade/MIME via Pillow antes da exibição."""
    clean_url = validate_non_empty(url, "URL da Evidência")
    if not clean_url.lower().startswith(("http://", "https://")):
        raise ValueError("URL de evidência inválida ou não suportada.")

    response = http_get(clean_url, timeout=timeout)
    response.raise_for_status()
    content = getattr(response, "content", b"") or b""
    headers = getattr(response, "headers", {}) or {}
    content_type = headers.get("Content-Type") or headers.get("content-type")
    filename = clean_url.rstrip("/").split("/")[-1].split("?")[0] or "evidencia"
    canonical_mime = validate_evidence_image(
        filename=filename,
        content=content,
        content_type=content_type,
    )
    return content, canonical_mime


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
