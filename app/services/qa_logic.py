"""Regras de negócio puras, sanitização e validações do QA Governance."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import unicodedata
from typing import Any, Iterable, Mapping, Sequence

import pandas as pd

from app.config import (
    BUG_CRITICAL_PRIORITIES,
    BUG_OPEN_STATUSES,
    CRITERIA_TEMPLATES,
    CRITERIOS_COLUMNS,
    PRIORIDADE_OPCOES,
    STATUS_OPCOES,
    TEST_TEMPLATES,
    TESTES_COLUMNS,
    USER_SESSION_KEYS,
)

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


def _last_non_blank(
    df: pd.DataFrame | None,
    column: str,
    default: str = "",
    allowed: Iterable[str] | None = None,
) -> str:
    """Retorna o último valor não vazio (e opcionalmente permitido) de uma coluna."""
    if df is None or df.empty or column not in df.columns:
        return default
    allowed_set = set(allowed) if allowed is not None else None
    for val in reversed(df[column].tolist()):
        cleaned = clean_trimmed(val)
        if not cleaned:
            continue
        if allowed_set is not None and cleaned not in allowed_set:
            continue
        return cleaned
    return default


def suggest_criterion_defaults(
    df_crits: pd.DataFrame | None,
    template_name: str = "Personalizado (em branco)",
) -> dict[str, str]:
    """Combina template de critério com valores recorrentes recentes do ciclo."""
    base = dict(CRITERIA_TEMPLATES.get(template_name, CRITERIA_TEMPLATES["Personalizado (em branco)"]))
    is_custom = template_name == "Personalizado (em branco)"

    recent_func = _last_non_blank(df_crits, "Funcionalidade", "")
    recent_tipo = _last_non_blank(df_crits, "Tipo", "Funcional")
    recent_prio = _last_non_blank(df_crits, "Prioridade", "Media", allowed=PRIORIDADE_OPCOES)
    recent_resp = _last_non_blank(df_crits, "Responsavel", "")

    if is_custom or not base.get("Funcionalidade"):
        base["Funcionalidade"] = recent_func
    if is_custom or not base.get("Tipo"):
        base["Tipo"] = recent_tipo
    if is_custom or base.get("Prioridade") not in PRIORIDADE_OPCOES:
        base["Prioridade"] = recent_prio
    if is_custom or not base.get("Responsavel"):
        base["Responsavel"] = recent_resp
    return base


def suggest_test_defaults(
    df_testes: pd.DataFrame | None,
    template_name: str = "Personalizado (em branco)",
) -> dict[str, str]:
    """Combina template de caso de teste com a funcionalidade recorrente do ciclo."""
    base = dict(TEST_TEMPLATES.get(template_name, TEST_TEMPLATES["Personalizado (em branco)"]))
    recent_func = _last_non_blank(df_testes, "Funcionalidade", "")
    if template_name == "Personalizado (em branco)" or not base.get("Funcionalidade"):
        base["Funcionalidade"] = recent_func
    return base


def _pick_field(row: Mapping[str, Any], *keys: str, default: str = "") -> str:
    for key in keys:
        if key in row:
            return clean_text(row.get(key), default)
    return default


def build_cloned_test_rows(
    source_rows: Sequence[Mapping[str, Any]],
    dest_exec_id: int,
    existing_dest_ids: Iterable[Any],
    *,
    reset_execution: bool = True,
) -> list[dict[str, Any]]:
    """Prepara payloads clonados de casos de teste com novos CT-XXX sequenciais."""
    known_ids = [clean_trimmed(item) for item in existing_dest_ids if clean_trimmed(item)]
    cloned: list[dict[str, Any]] = []

    for row in source_rows:
        new_id = compute_next_auto_id("CT", known_ids)
        known_ids.append(new_id)

        raw_status = clean_trimmed(
            row.get("status") if "status" in row else row.get("Status"),
            "Pendente",
        )
        raw_obs = _pick_field(row, "observacao", "Observacao", default="")
        cloned.append(
            {
                "exec_id": dest_exec_id,
                "test_id": new_id,
                "funcionalidade": _pick_field(row, "funcionalidade", "Funcionalidade", default=""),
                "titulo": _pick_field(row, "titulo", "Titulo", default=""),
                "passos": _pick_field(row, "passos", "Passos", default=""),
                "esperado": _pick_field(row, "esperado", "Esperado", default=""),
                "status": "Pendente" if reset_execution else (raw_status or "Pendente"),
                "observacao": "" if reset_execution else raw_obs,
            }
        )

    return cloned


def build_cloned_criteria_rows(
    source_rows: Sequence[Mapping[str, Any]],
    dest_exec_id: int,
    *,
    reset_execution: bool = True,
) -> list[dict[str, Any]]:
    """Prepara payloads clonados de critérios de aceite para um novo ciclo."""
    cloned: list[dict[str, Any]] = []
    for idx, row in enumerate(source_rows, start=1):
        crit_id = clean_trimmed(
            row.get("crit_id") if "crit_id" in row else row.get("ID"),
            f"CA-{idx:03d}",
        )
        raw_status = clean_trimmed(
            row.get("status") if "status" in row else row.get("Status"),
            "Pendente",
        )
        cloned.append(
            {
                "exec_id": dest_exec_id,
                "crit_id": crit_id,
                "funcionalidade": _pick_field(row, "funcionalidade", "Funcionalidade", default=""),
                "descricao": _pick_field(row, "descricao", "Descricao", default=""),
                "tipo": _pick_field(row, "tipo", "Tipo", default=""),
                "prioridade": clean_trimmed(
                    row.get("prioridade") if "prioridade" in row else row.get("Prioridade"),
                    "",
                ),
                "responsavel": _pick_field(row, "responsavel", "Responsavel", default=""),
                "status": "Pendente" if reset_execution else (raw_status or "Pendente"),
            }
        )
    return cloned


def filter_tests_df(
    df_testes: pd.DataFrame | None,
    *,
    modulo: str = "Todos",
    status: str = "Todos",
    search_text: str = "",
    only_unlinked: bool = False,
    linked_test_ids: Iterable[Any] | None = None,
) -> pd.DataFrame:
    """Filtra casos de teste por módulo, status, busca textual e ausência de vínculo."""
    if df_testes is None:
        return pd.DataFrame(columns=list(TESTES_COLUMNS))
    if df_testes.empty:
        return df_testes.copy()

    filtered = df_testes.copy()

    clean_mod = clean_trimmed(modulo)
    if clean_mod and clean_mod != "Todos" and "Funcionalidade" in filtered.columns:
        mask_mod = filtered["Funcionalidade"].apply(lambda v: clean_trimmed(v) == clean_mod)
        filtered = filtered[mask_mod]

    clean_status = clean_trimmed(status)
    if clean_status and clean_status != "Todos" and "Status" in filtered.columns:
        mask_status = filtered["Status"].apply(lambda v: clean_trimmed(v) == clean_status)
        filtered = filtered[mask_status]

    if only_unlinked and "ID" in filtered.columns:
        linked_set = {
            clean_trimmed(item)
            for item in (linked_test_ids if linked_test_ids is not None else ())
            if clean_trimmed(item)
        }
        mask_unlinked = filtered["ID"].apply(lambda v: clean_trimmed(v) not in linked_set)
        filtered = filtered[mask_unlinked]

    query = clean_trimmed(search_text).lower()
    if query:
        searchable_cols = [
            col
            for col in ("ID", "Funcionalidade", "Titulo", "Passos", "Esperado", "Observacao")
            if col in filtered.columns
        ]
        if searchable_cols:
            mask_text = filtered[searchable_cols].apply(
                lambda row: any(query in clean_text(row[col], "").lower() for col in searchable_cols),
                axis=1,
            )
            filtered = filtered[mask_text]

    return filtered.reset_index(drop=True)


def diff_link_targets(
    existing_targets: Iterable[Any],
    desired_targets: Iterable[Any],
) -> tuple[list[str], list[str]]:
    """Calcula alvos a inserir e remover preservando ordem e unicidade."""
    existing_list = list(
        dict.fromkeys(clean_trimmed(item) for item in existing_targets if clean_trimmed(item))
    )
    desired_list = list(
        dict.fromkeys(clean_trimmed(item) for item in desired_targets if clean_trimmed(item))
    )
    existing_set = set(existing_list)
    desired_set = set(desired_list)

    to_add = [item for item in desired_list if item not in existing_set]
    to_remove = [item for item in existing_list if item not in desired_set]
    return to_add, to_remove


def compute_criteria_coverage_status(statuses: Sequence[Any]) -> str:
    """Consolida o status de cobertura de um critério a partir dos casos vinculados."""
    normalized = [clean_trimmed(status, "Pendente") for status in statuses]
    if not normalized:
        return "Sem Vínculo"
    for priority_status in ("Falha", "Bloqueado", "Em Execucao", "Pendente"):
        if priority_status in normalized:
            return priority_status
    if all(status == "N/A" for status in normalized):
        return "N/A"
    return "OK"


def filter_unlinked_criteria(
    df_crits: pd.DataFrame | None,
    links: Sequence[Mapping[str, Any]],
) -> pd.DataFrame:
    """Retorna apenas os critérios de aceite sem nenhum caso de teste vinculado."""
    if df_crits is None:
        return pd.DataFrame(columns=["ID", "Funcionalidade", "Descricao", "Tipo", "Prioridade", "Responsavel", "Status"])
    if df_crits.empty or "ID" not in df_crits.columns:
        return df_crits.copy()

    linked_crits = {
        clean_trimmed(row.get("crit_id"))
        for row in links
        if clean_trimmed(row.get("crit_id"))
    }
    mask = df_crits["ID"].apply(lambda v: clean_trimmed(v) not in linked_crits)
    return df_crits[mask].reset_index(drop=True)


def build_criteria_coverage_df(
    df_crits: pd.DataFrame | None,
    df_testes: pd.DataFrame | None,
    links: Sequence[Mapping[str, Any]],
) -> pd.DataFrame:
    """Calcula visão de cobertura (qtd casos, IDs vinculados e status consolidado) por critério."""
    columns = ["ID", "Funcionalidade", "Descricao", "Qtd_Casos", "Casos_Vinculados", "Status_Cobertura"]
    if df_crits is None or df_crits.empty:
        return pd.DataFrame(columns=columns)

    test_status_by_id: dict[str, str] = {}
    if df_testes is not None and not df_testes.empty and "ID" in df_testes.columns:
        for _, trow in df_testes.iterrows():
            tid = clean_trimmed(trow.get("ID"))
            if tid:
                test_status_by_id[tid] = clean_trimmed(trow.get("Status"), "Pendente")

    tests_by_crit: dict[str, list[str]] = {}
    for link in links:
        cid = clean_trimmed(link.get("crit_id"))
        tid = clean_trimmed(link.get("test_id"))
        if not cid or not tid:
            continue
        bucket = tests_by_crit.setdefault(cid, [])
        if tid not in bucket:
            bucket.append(tid)

    rows: list[dict[str, Any]] = []
    for _, crow in df_crits.iterrows():
        cid = clean_trimmed(crow.get("ID"))
        linked_tids = sorted(tests_by_crit.get(cid, []))
        statuses = [test_status_by_id.get(tid, "Pendente") for tid in linked_tids]
        rows.append(
            {
                "ID": cid,
                "Funcionalidade": clean_text(crow.get("Funcionalidade"), ""),
                "Descricao": clean_text(crow.get("Descricao"), ""),
                "Qtd_Casos": len(linked_tids),
                "Casos_Vinculados": ", ".join(linked_tids) if linked_tids else "-",
                "Status_Cobertura": compute_criteria_coverage_status(statuses),
            }
        )

    return pd.DataFrame(rows, columns=columns)


def merge_filtered_edits(
    df_all: pd.DataFrame | None,
    df_edited_filtered: pd.DataFrame | None,
    visible_ids: Iterable[Any] | None = None,
    *,
    default_columns: Sequence[str] = TESTES_COLUMNS,
) -> pd.DataFrame:
    """Mescla edições de uma grade filtrada sobre o conjunto completo preservando linhas ocultas."""
    columns = (
        list(df_all.columns)
        if df_all is not None and len(df_all.columns) > 0
        else list(default_columns)
    )
    if df_edited_filtered is None:
        return df_all.copy() if df_all is not None else pd.DataFrame(columns=columns)

    visible_set = {
        clean_trimmed(item)
        for item in (visible_ids if visible_ids is not None else [])
        if clean_trimmed(item)
    }

    edited_by_id: dict[str, dict[str, Any]] = {}
    for idx, (_, row) in enumerate(df_edited_filtered.iterrows(), start=1):
        tid = clean_trimmed(row.get("ID"))
        if not tid:
            raise ValueError(f"Linha {idx}: o campo 'ID' não pode ficar vazio.")
        if tid in edited_by_id:
            raise ValueError(f"ID duplicado encontrado na tabela: '{tid}'.")
        edited_by_id[tid] = {col: row.get(col, "") for col in columns}

    if df_all is None or df_all.empty:
        return pd.DataFrame(list(edited_by_id.values()), columns=columns)

    hidden_ids = {
        clean_trimmed(row.get("ID"))
        for _, row in df_all.iterrows()
        if clean_trimmed(row.get("ID")) and clean_trimmed(row.get("ID")) not in visible_set
    }
    collision = next((tid for tid in edited_by_id if tid in hidden_ids), None)
    if collision is not None:
        raise ValueError(f"ID duplicado encontrado na tabela (oculto pelo filtro): '{collision}'.")

    merged_rows: list[dict[str, Any]] = []
    for _, row in df_all.iterrows():
        tid = clean_trimmed(row.get("ID"))
        if tid not in visible_set:
            merged_rows.append({col: row.get(col, "") for col in columns})
        elif tid in edited_by_id:
            merged_rows.append(edited_by_id.pop(tid))

    merged_rows.extend(edited_by_id.values())
    return pd.DataFrame(merged_rows, columns=columns)


def merge_filtered_test_edits(
    df_all: pd.DataFrame | None,
    df_edited_filtered: pd.DataFrame | None,
    visible_ids: Iterable[Any] | None = None,
) -> pd.DataFrame:
    """Mescla edições da grade filtrada de casos de teste preservando linhas ocultas."""
    return merge_filtered_edits(
        df_all,
        df_edited_filtered,
        visible_ids=visible_ids,
        default_columns=TESTES_COLUMNS,
    )


def merge_filtered_criteria_edits(
    df_all: pd.DataFrame | None,
    df_edited_filtered: pd.DataFrame | None,
    visible_ids: Iterable[Any] | None = None,
) -> pd.DataFrame:
    """Mescla edições da grade filtrada de critérios preservando linhas ocultas."""
    return merge_filtered_edits(
        df_all,
        df_edited_filtered,
        visible_ids=visible_ids,
        default_columns=CRITERIOS_COLUMNS,
    )


def filter_criteria_df(
    df_crits: pd.DataFrame | None,
    *,
    modulo: str = "Todos",
    status: str = "Todos",
    prioridade: str = "Todos",
    search_text: str = "",
    only_unlinked: bool = False,
    linked_crit_ids: Iterable[Any] | None = None,
) -> pd.DataFrame:
    """Filtra critérios de aceite por módulo, status, prioridade, texto e ausência de vínculo."""
    if df_crits is None:
        return pd.DataFrame(columns=list(CRITERIOS_COLUMNS))
    if df_crits.empty:
        return df_crits.copy()

    filtered = df_crits.copy()

    for col_name, filter_val in (
        ("Funcionalidade", modulo),
        ("Status", status),
        ("Prioridade", prioridade),
    ):
        clean_val = clean_trimmed(filter_val)
        if clean_val and clean_val != "Todos" and col_name in filtered.columns:
            mask = filtered[col_name].apply(lambda v: clean_trimmed(v) == clean_val)
            filtered = filtered[mask]

    if only_unlinked and "ID" in filtered.columns:
        linked_set = {
            clean_trimmed(item)
            for item in (linked_crit_ids if linked_crit_ids is not None else ())
            if clean_trimmed(item)
        }
        filtered = filtered[filtered["ID"].apply(lambda v: clean_trimmed(v) not in linked_set)]

    query = clean_trimmed(search_text).lower()
    if query:
        searchable_cols = [
            col
            for col in ("ID", "Funcionalidade", "Descricao", "Tipo", "Prioridade", "Responsavel")
            if col in filtered.columns
        ]
        if searchable_cols:
            mask_text = filtered[searchable_cols].apply(
                lambda row: any(query in clean_text(row[col], "").lower() for col in searchable_cols),
                axis=1,
            )
            filtered = filtered[mask_text]

    return filtered.reset_index(drop=True)


def wrap_label(
    value: Any,
    *,
    max_line_len: int = 22,
    max_lines: int = 2,
    line_break: str = "<br>",
    default: str = "Sem Módulo",
) -> str:
    """Quebra rótulos longos em múltiplas linhas para manter eixos e títulos legíveis."""
    text = re.sub(r"\s+", " ", clean_trimmed(value, default)).strip()
    if not text:
        return default
    if max_line_len <= 1:
        return text

    words = text.split(" ")
    lines: list[str] = []
    current = ""

    for word in words:
        while len(word) > max_line_len:
            if current:
                lines.append(current)
                current = ""
            lines.append(word[:max_line_len])
            word = word[max_line_len:]

        candidate = f"{current} {word}".strip() if current else word
        if len(candidate) <= max_line_len:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word

    if current:
        lines.append(current)

    if len(lines) > max_lines:
        kept = lines[:max_lines]
        tail = kept[-1]
        if len(tail) >= max_line_len:
            tail = tail[: max(1, max_line_len - 1)].rstrip()
        kept[-1] = f"{tail}…"
        return line_break.join(kept)

    return line_break.join(lines)


def soft_wrap_long_tokens(
    value: Any,
    max_token_len: int = 24,
    default: str = "",
) -> str:
    """Insere quebras suaves em tokens contínuos muito longos preservando espaços e quebras."""
    text = clean_text(value, default)
    if not text or max_token_len <= 1:
        return text

    def _split_token(token: str) -> str:
        if len(token) <= max_token_len:
            return token
        return " ".join(
            token[i : i + max_token_len] for i in range(0, len(token), max_token_len)
        )

    wrapped_lines: list[str] = []
    for line in text.splitlines(keepends=False):
        parts = re.split(r"(\s+)", line)
        rebuilt = "".join(
            part if (not part or part.isspace()) else _split_token(part)
            for part in parts
        )
        wrapped_lines.append(rebuilt)
    return "\n".join(wrapped_lines)


def build_cycle_pdf_filename(ciclo_ativo: Any, max_slug_len: int = 60) -> str:
    """Gera nome de arquivo seguro e limitado para download do relatório PDF."""
    raw_title = clean_trimmed(ciclo_ativo, "relatorio")
    safe = sanitize_filename(raw_title)
    stem, _ = os.path.splitext(safe)
    if stem.lower().startswith("qa_"):
        stem = stem[3:] or "relatorio"
    if len(stem) > max_slug_len:
        stem = stem[:max_slug_len].rstrip("._-") or "relatorio"
    return f"QA_{stem}.pdf"


def compute_cycle_health_summary(
    df_testes: pd.DataFrame | None,
    df_crits: pd.DataFrame | None = None,
    links: Sequence[Mapping[str, Any]] | None = None,
    df_bugs: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Calcula indicadores executivos de estado atual e prontidão de QA do ciclo."""
    tests_df = df_testes if df_testes is not None else pd.DataFrame()
    crits_df = df_crits if df_crits is not None else pd.DataFrame()
    bugs_df = df_bugs if df_bugs is not None else pd.DataFrame()
    links_list = list(links or [])

    status_counts: dict[str, int] = {status: 0 for status in STATUS_OPCOES}
    total_tests = len(tests_df) if not tests_df.empty else 0
    if total_tests > 0 and "Status" in tests_df.columns:
        for raw_status in tests_df["Status"].tolist():
            norm_status = clean_trimmed(raw_status, "Pendente")
            if norm_status not in status_counts:
                status_counts[norm_status] = 0
            status_counts[norm_status] += 1
    elif total_tests > 0:
        status_counts["Pendente"] = total_tests

    ok_tests = status_counts.get("OK", 0)
    failed_tests = status_counts.get("Falha", 0)
    blocked_tests = status_counts.get("Bloqueado", 0)
    failed_blocked_tests = failed_tests + blocked_tests
    in_progress_tests = status_counts.get("Em Execucao", 0)
    pending_tests = status_counts.get("Pendente", 0)
    na_tests = status_counts.get("N/A", 0)

    applicable_tests = max(0, total_tests - na_tests)
    executed_tests = ok_tests + failed_blocked_tests
    execution_rate = round((executed_tests / applicable_tests) * 100.0, 1) if applicable_tests > 0 else 0.0
    pass_rate = round((ok_tests / applicable_tests) * 100.0, 1) if applicable_tests > 0 else 0.0

    cov_df = build_criteria_coverage_df(crits_df, tests_df, links_list)
    total_crits = len(cov_df)
    covered_crits = int((cov_df["Qtd_Casos"] > 0).sum()) if total_crits > 0 else 0
    uncovered_crits = total_crits - covered_crits
    crits_ready = int((cov_df["Status_Cobertura"] == "OK").sum()) if total_crits > 0 else 0
    crits_risk = int(cov_df["Status_Cobertura"].isin(["Falha", "Bloqueado"]).sum()) if total_crits > 0 else 0
    coverage_rate = round((covered_crits / total_crits) * 100.0, 1) if total_crits > 0 else 0.0

    total_bugs = len(bugs_df) if not bugs_df.empty else 0
    open_bugs = 0
    critical_open_bugs = 0
    integrated_bugs = 0
    if total_bugs > 0:
        for _, brow in bugs_df.iterrows():
            b_status = clean_trimmed(brow.get("status"), "Novo")
            b_prio = clean_trimmed(brow.get("prioridade"), "Media")
            b_int = clean_trimmed(brow.get("status_integracao"), "Nao Integrado")
            is_open = b_status in BUG_OPEN_STATUSES
            if is_open:
                open_bugs += 1
                if b_prio in BUG_CRITICAL_PRIORITIES:
                    critical_open_bugs += 1
            if b_int == "Integrado":
                integrated_bugs += 1

    if total_tests == 0:
        readiness_label = "Sem Casos de Teste"
        readiness_level = "info"
    elif failed_blocked_tests > 0 or critical_open_bugs > 0:
        readiness_label = "Com Bloqueios / Atenção"
        readiness_level = "error"
    elif executed_tests == 0 and in_progress_tests == 0:
        readiness_label = "Sem Execução"
        readiness_level = "warning"
    elif pending_tests > 0 or in_progress_tests > 0 or open_bugs > 0:
        readiness_label = "Em Andamento"
        readiness_level = "warning"
    elif ok_tests > 0:
        readiness_label = "Apto para Liberação"
        readiness_level = "success"
    else:
        readiness_label = "Sem Execução"
        readiness_level = "warning"

    return {
        "total_tests": total_tests,
        "applicable_tests": applicable_tests,
        "executed_tests": executed_tests,
        "ok_tests": ok_tests,
        "failed_tests": failed_tests,
        "blocked_tests": blocked_tests,
        "failed_blocked_tests": failed_blocked_tests,
        "in_progress_tests": in_progress_tests,
        "pending_tests": pending_tests,
        "na_tests": na_tests,
        "execution_rate": execution_rate,
        "pass_rate": pass_rate,
        "status_counts": status_counts,
        "total_crits": total_crits,
        "covered_crits": covered_crits,
        "uncovered_crits": uncovered_crits,
        "crits_ready": crits_ready,
        "crits_risk": crits_risk,
        "coverage_rate": coverage_rate,
        "total_bugs": total_bugs,
        "open_bugs": open_bugs,
        "critical_open_bugs": critical_open_bugs,
        "integrated_bugs": integrated_bugs,
        "readiness_label": readiness_label,
        "readiness_level": readiness_level,
    }


def build_module_health_df(
    df_testes: pd.DataFrame | None,
    df_crits: pd.DataFrame | None = None,
    links: Sequence[Mapping[str, Any]] | None = None,
    df_bugs: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Consolida o estado atual de testes, critérios e bugs por módulo."""
    columns = [
        "Modulo",
        "Total_Casos",
        "Executados",
        "OK",
        "Falha_Bloq",
        "Pendentes",
        "Taxa_Aprovacao_Pct",
        "Criterios",
        "Criterios_Cobertos",
        "Bugs_Abertos",
        "Total_Bugs",
        "Situacao",
    ]
    tests_df = df_testes if df_testes is not None else pd.DataFrame()
    crits_df = df_crits if df_crits is not None else pd.DataFrame()
    bugs_df = df_bugs if df_bugs is not None else pd.DataFrame()
    cov_df = build_criteria_coverage_df(crits_df, tests_df, list(links or []))

    modules: dict[str, dict[str, Any]] = {}

    def _bucket(raw_mod: Any) -> dict[str, Any]:
        mod_name = clean_trimmed(raw_mod, "Sem Módulo")
        return modules.setdefault(
            mod_name,
            {
                "Modulo": mod_name,
                "Total_Casos": 0,
                "Executados": 0,
                "OK": 0,
                "Falha_Bloq": 0,
                "Pendentes": 0,
                "NA": 0,
                "Taxa_Aprovacao_Pct": 0.0,
                "Criterios": 0,
                "Criterios_Cobertos": 0,
                "Bugs_Abertos": 0,
                "Critical_Bugs_Abertos": 0,
                "Total_Bugs": 0,
            },
        )

    if not tests_df.empty:
        for _, row in tests_df.iterrows():
            entry = _bucket(row.get("Funcionalidade"))
            status = clean_trimmed(row.get("Status"), "Pendente")
            entry["Total_Casos"] += 1
            if status == "OK":
                entry["OK"] += 1
                entry["Executados"] += 1
            elif status in {"Falha", "Bloqueado"}:
                entry["Falha_Bloq"] += 1
                entry["Executados"] += 1
            elif status == "N/A":
                entry["NA"] += 1
            else:
                entry["Pendentes"] += 1

    if not cov_df.empty:
        for _, row in cov_df.iterrows():
            entry = _bucket(row.get("Funcionalidade"))
            entry["Criterios"] += 1
            if int(row.get("Qtd_Casos", 0)) > 0:
                entry["Criterios_Cobertos"] += 1

    if not bugs_df.empty:
        for _, row in bugs_df.iterrows():
            entry = _bucket(row.get("funcionalidade"))
            entry["Total_Bugs"] += 1
            b_status = clean_trimmed(row.get("status"), "Novo")
            b_prio = clean_trimmed(row.get("prioridade"), "Media")
            if b_status in BUG_OPEN_STATUSES:
                entry["Bugs_Abertos"] += 1
                if b_prio in BUG_CRITICAL_PRIORITIES:
                    entry["Critical_Bugs_Abertos"] += 1

    if not modules:
        return pd.DataFrame(columns=columns)

    rows: list[dict[str, Any]] = []
    for entry in modules.values():
        applicable = max(0, entry["Total_Casos"] - entry["NA"])
        pass_pct = round((entry["OK"] / applicable) * 100.0, 1) if applicable > 0 else 0.0
        if entry["Falha_Bloq"] > 0 or entry["Critical_Bugs_Abertos"] > 0:
            situacao = "Crítico"
        elif entry["Pendentes"] > 0 or entry["Bugs_Abertos"] > 0:
            situacao = "Atenção"
        elif entry["OK"] > 0:
            situacao = "OK"
        elif entry["NA"] > 0:
            situacao = "N/A"
        else:
            situacao = "Sem Casos"

        rows.append(
            {
                "Modulo": entry["Modulo"],
                "Total_Casos": entry["Total_Casos"],
                "Executados": entry["Executados"],
                "OK": entry["OK"],
                "Falha_Bloq": entry["Falha_Bloq"],
                "Pendentes": entry["Pendentes"],
                "Taxa_Aprovacao_Pct": pass_pct,
                "Criterios": entry["Criterios"],
                "Criterios_Cobertos": entry["Criterios_Cobertos"],
                "Bugs_Abertos": entry["Bugs_Abertos"],
                "Total_Bugs": entry["Total_Bugs"],
                "Situacao": situacao,
            }
        )

    rows.sort(
        key=lambda r: (
            -r["Falha_Bloq"],
            -r["Bugs_Abertos"],
            -r["Pendentes"],
            r["Modulo"].lower(),
        )
    )
    return pd.DataFrame(rows, columns=columns)
