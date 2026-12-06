"""Validação pré-upload de integridade, assinatura binária e MIME type de evidências."""

from __future__ import annotations

import io
import os

from PIL import Image, UnidentifiedImageError

from app.config import (
    EVIDENCE_ALLOWED_MIME_TYPES,
    EVIDENCE_ALLOWED_TYPES,
    EVIDENCE_MAX_BYTES,
)

_FORMAT_TO_MIME = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
}


def _normalize_mime_type(content_type: str | None) -> str | None:
    if not content_type:
        return None
    normalized = content_type.split(";", 1)[0].strip().lower()
    if normalized == "image/jpg":
        return "image/jpeg"
    return normalized or None


def _has_valid_magic_bytes(content: bytes) -> bool:
    return content.startswith(b"\x89PNG\r\n\x1a\n") or content.startswith(b"\xff\xd8\xff")


def validate_evidence_image(
    filename: str,
    content: bytes,
    content_type: str | None = None,
    max_bytes: int = EVIDENCE_MAX_BYTES,
) -> str:
    """Valida extensão, tamanho, MIME type, magic bytes e decodificação de imagem.

    Retorna o MIME type canônico (``image/png`` ou ``image/jpeg``).
    """
    if not content:
        raise ValueError("O arquivo de evidência está vazio.")

    if len(content) > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise ValueError(f"O arquivo de evidência excede o limite máximo de {max_mb:.1f} MB.")

    _, ext = os.path.splitext((filename or "").strip().lower())
    clean_ext = ext.lstrip(".")
    if clean_ext and clean_ext not in EVIDENCE_ALLOWED_TYPES:
        allowed = ", ".join(EVIDENCE_ALLOWED_TYPES).upper()
        raise ValueError(f"Extensão de evidência não permitida (use {allowed}).")

    normalized_mime = _normalize_mime_type(content_type)
    if normalized_mime is not None and normalized_mime not in EVIDENCE_ALLOWED_MIME_TYPES:
        raise ValueError(
            f"MIME type não permitido para evidência: '{normalized_mime}'. "
            "Envie uma imagem PNG ou JPEG válida."
        )

    if not _has_valid_magic_bytes(content):
        raise ValueError("Arquivo inválido: os bytes não correspondem a uma imagem PNG ou JPEG.")

    try:
        with Image.open(io.BytesIO(content)) as img:
            img_format = (img.format or "").upper()
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ValueError("Arquivo de imagem corrompido ou ilegível.") from exc

    canonical_mime = _FORMAT_TO_MIME.get(img_format)
    if canonical_mime is None:
        raise ValueError(f"Formato de imagem não suportado: '{img_format or 'desconhecido'}'.")

    if normalized_mime is not None and normalized_mime != canonical_mime:
        raise ValueError(
            f"MIME type informado ('{normalized_mime}') diverge do conteúdo real ('{canonical_mime}')."
        )

    if clean_ext == "png" and canonical_mime != "image/png":
        raise ValueError("Extensão '.png' não corresponde ao conteúdo real da imagem.")
    if clean_ext in {"jpg", "jpeg"} and canonical_mime != "image/jpeg":
        raise ValueError("Extensão JPEG não corresponde ao conteúdo real da imagem.")

    return canonical_mime
