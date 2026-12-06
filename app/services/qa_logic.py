"""Regras de negócio puras, sanitização e validações do QA Governance."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import unicodedata
from typing import Any, Iterable, Mapping

import pandas as pd

from app.config import USER_SESSION_KEYS

_SCRYPT_PREFIX = "scrypt"
_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1


def is_blank(value: Any) -> bool:
    """Retorna True se o valor for None, NaN/NA ou string vazia/espaços."""
    if value is None:
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass
    return isinstance(value, str) and value.strip() == ""


def clean_text(value: Any, default: str = "") -> str:
    """Converte valor potencialmente None/NaN para string preservando quebras de linha."""
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    return str(value)


def clean_trimmed(value: Any, default: str = "") -> str:
    """Converte valor potencialmente None/NaN para string removendo espaços das pontas."""
    if is_blank(value):
        return default
    return str(value).strip()


def validate_non_empty(value: Any, field_name: str) -> str:
    """Valida que um campo textual obrigatório não está vazio."""
    cleaned = clean_trimmed(value)
    if not cleaned:
        raise ValueError(f"O campo '{field_name}' é obrigatório.")
    return cleaned


def compute_next_auto_id(prefix: str, existing_ids: Iterable[Any]) -> str:
    """Calcula o próximo ID sequencial (<prefix>-XXX) a partir do maior sufixo numérico válido."""
    max_num = 0
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$")

    for raw_id in existing_ids:
        candidate = clean_trimmed(raw_id)
        if not candidate:
            continue
        match = pattern.match(candidate)
        if not match:
            continue
        num = int(match.group(1))
        if num > max_num:
            max_num = num

    return f"{prefix}-{max_num + 1:03d}"


def compute_integration_status(external_id: Any) -> str:
    """Calcula o status de integração de bug tratando corretamente None e NaN."""
    return "Nao Integrado" if is_blank(external_id) else "Integrado"


def sanitize_filename(filename: str) -> str:
    """Sanitiza nome de arquivo para uso seguro em chaves do Supabase Storage."""
    base = os.path.basename(clean_trimmed(filename, "evidencia"))
    stem, ext = os.path.splitext(base)

    normalized_stem = (
        unicodedata.normalize("NFKD", stem)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", normalized_stem).strip("._-")
    if not safe_stem:
        safe_stem = "evidencia"

    safe_ext = re.sub(r"[^A-Za-z0-9.]+", "", ext).lower()
    return f"{safe_stem}{safe_ext}"


def _sanitize_table_rows(
    df: pd.DataFrame,
    exec_id: int,
    db_id_field: str,
    column_map: Mapping[str, str],
    defaults: Mapping[str, str],
) -> list[dict[str, Any]]:
    """Valida unicidade/obrigatoriedade de ID e normaliza células NaN/None para persistência."""
    if df is None or df.empty:
        return []

    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for idx, row in df.iterrows():
        record_id = clean_trimmed(row.get("ID"))
        if not record_id:
            raise ValueError(f"Linha {idx + 1}: o campo 'ID' não pode ficar vazio.")
        if record_id in seen_ids:
            raise ValueError(f"ID duplicado encontrado na tabela: '{record_id}'.")
        seen_ids.add(record_id)

        payload: dict[str, Any] = {"exec_id": exec_id, db_id_field: record_id}
        for ui_col, db_col in column_map.items():
            default_val = defaults.get(db_col, "")
            raw_val = row.get(ui_col)
            if db_col in {"status", "prioridade"}:
                payload[db_col] = clean_trimmed(raw_val, default_val)
            else:
                payload[db_col] = clean_text(raw_val, default_val)
        rows.append(payload)

    return rows


def sanitize_criteria_rows(df: pd.DataFrame, exec_id: int) -> list[dict[str, Any]]:
    """Normaliza e valida as linhas do editor de Critérios de Aceite."""
    return _sanitize_table_rows(
        df=df,
        exec_id=exec_id,
        db_id_field="crit_id",
        column_map={
            "Funcionalidade": "funcionalidade",
            "Descricao": "descricao",
            "Tipo": "tipo",
            "Prioridade": "prioridade",
            "Responsavel": "responsavel",
            "Status": "status",
        },
        defaults={"status": "Pendente"},
    )


def sanitize_test_rows(df: pd.DataFrame, exec_id: int) -> list[dict[str, Any]]:
    """Normaliza e valida as linhas do editor de Casos de Teste."""
    return _sanitize_table_rows(
        df=df,
        exec_id=exec_id,
        db_id_field="test_id",
        column_map={
            "Funcionalidade": "funcionalidade",
            "Titulo": "titulo",
            "Passos": "passos",
            "Esperado": "esperado",
            "Status": "status",
            "Observacao": "observacao",
        },
        defaults={"status": "Pendente"},
    )


def diff_records_by_key(
    existing_rows: list[dict[str, Any]],
    target_rows: list[dict[str, Any]],
    key_field: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[Any]]:
    """Calcula registros a inserir, atualizar e remover comparando pelo campo chave."""
    existing_by_key = {row[key_field]: row for row in existing_rows if key_field in row}
    target_by_key = {row[key_field]: row for row in target_rows}

    to_insert: list[dict[str, Any]] = []
    to_update: list[dict[str, Any]] = []

    for row in target_rows:
        key = row[key_field]
        if key not in existing_by_key:
            to_insert.append(row)
        else:
            current = existing_by_key[key]
            changed = any(current.get(k) != v for k, v in row.items())
            if changed:
                to_update.append(row)

    keys_to_delete = [key for key in existing_by_key if key not in target_by_key]
    return to_insert, to_update, keys_to_delete


def hash_password(password: str, salt: bytes | None = None) -> str:
    """Gera hash seguro com scrypt e salt aleatório no formato scrypt$salt$digest."""
    salt_bytes = salt if salt is not None else os.urandom(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt_bytes,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
    )
    return f"{_SCRYPT_PREFIX}${salt_bytes.hex()}${digest.hex()}"


def verify_password(password: str, stored_value: str | None) -> tuple[bool, bool]:
    """Verifica senha contra hash scrypt ou legado em texto plano.

    Retorna ``(valido, precisa_rehash)``.
    """
    if not password or not stored_value:
        return False, False

    if stored_value.startswith(f"{_SCRYPT_PREFIX}$"):
        parts = stored_value.split("$")
        if len(parts) != 3:
            return False, False
        try:
            salt_bytes = bytes.fromhex(parts[1])
            expected_digest = bytes.fromhex(parts[2])
        except ValueError:
            return False, False

        actual_digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt_bytes,
            n=_SCRYPT_N,
            r=_SCRYPT_R,
            p=_SCRYPT_P,
        )
        return hmac.compare_digest(actual_digest, expected_digest), False

    # Compatibilidade transitória para senhas legadas antes da migração para hash.
    is_valid = hmac.compare_digest(password, stored_value)
    return is_valid, is_valid


def sanitize_user_session(user_row: Mapping[str, Any]) -> dict[str, Any]:
    """Extrai apenas atributos não sensíveis do usuário para armazenar na sessão."""
    sanitized = {key: user_row.get(key) for key in USER_SESSION_KEYS}
    sanitized["pode_ver_todos"] = bool(sanitized.get("pode_ver_todos"))
    return sanitized
