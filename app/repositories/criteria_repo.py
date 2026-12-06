"""Repositório para critérios de aceite (tabela criterios)."""

from __future__ import annotations

import pandas as pd
from supabase import Client

from app.config import CRITERIOS_COLUMNS, CRITERIOS_DB_FIELDS
from app.repositories.base import import_child_records_batch, rows_to_dataframe, sync_child_records
from app.services.qa_logic import (
    clean_text,
    clean_trimmed,
    compute_next_auto_id,
    sanitize_criteria_rows,
    validate_non_empty,
)
from app.supabase_client import execute_query


def fetch_criteria(client: Client, exec_id: int) -> pd.DataFrame:
    """Busca critérios do ciclo ativo ordenados por crit_id."""

    def _fetch() -> list[dict]:
        resp = (
            client.table("criterios")
            .select(", ".join(CRITERIOS_DB_FIELDS))
            .eq("exec_id", exec_id)
            .order("crit_id", desc=False)
            .execute()
        )
        return resp.data or []

    rows = execute_query("carregar critérios de aceite", _fetch)
    return rows_to_dataframe(rows, CRITERIOS_DB_FIELDS, CRITERIOS_COLUMNS)


def create_criterion(
    client: Client,
    exec_id: int,
    *,
    funcionalidade: str = "",
    descricao: str = "",
    tipo: str = "",
    prioridade: str = "Media",
    responsavel: str = "",
    status: str = "Pendente",
    require_description: bool = False,
) -> str:
    """Gera o próximo CA-XXX válido no ciclo e insere critério com payload inicial."""
    clean_desc = (
        validate_non_empty(descricao, "Descrição")
        if require_description
        else clean_text(descricao, "")
    )
    payload = {
        "exec_id": exec_id,
        "funcionalidade": clean_text(funcionalidade, ""),
        "descricao": clean_desc,
        "tipo": clean_text(tipo, ""),
        "prioridade": clean_trimmed(prioridade, "Media"),
        "responsavel": clean_text(responsavel, ""),
        "status": clean_trimmed(status, "Pendente"),
    }

    def _create() -> str:
        existing_resp = (
            client.table("criterios")
            .select("crit_id")
            .eq("exec_id", exec_id)
            .execute()
        )
        existing_ids = [r.get("crit_id") for r in (existing_resp.data or [])]
        next_id = compute_next_auto_id("CA", existing_ids)
        client.table("criterios").insert({"crit_id": next_id, **payload}).execute()
        return next_id

    return execute_query("criar critério de aceite", _create)


def create_empty_criterion(client: Client, exec_id: int) -> str:
    """Gera o próximo CA-XXX válido no ciclo e insere critério inicial Pendente."""
    return create_criterion(client, exec_id, prioridade="", status="Pendente")


def save_criteria(client: Client, exec_id: int, df_edited: pd.DataFrame) -> None:
    """Valida, sanitiza NaN e sincroniza critérios de forma não destrutiva."""
    target_rows = sanitize_criteria_rows(df_edited, exec_id)
    sync_child_records(
        client=client,
        table="criterios",
        exec_id=exec_id,
        key_field="crit_id",
        db_fields=CRITERIOS_DB_FIELDS,
        target_rows=target_rows,
        operation_label="salvar critérios de aceite",
    )


def import_criteria_batch(
    client: Client,
    exec_id: int,
    to_insert: list[dict],
    to_update: list[dict],
) -> dict[str, int]:
    """Importa critérios em lote (inserção e atualização não destrutiva)."""
    return import_child_records_batch(
        client=client,
        table="criterios",
        exec_id=exec_id,
        key_field="crit_id",
        to_insert=to_insert,
        to_update=to_update,
        operation_label="importar critérios de aceite em lote",
    )
