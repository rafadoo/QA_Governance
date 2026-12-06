"""Repositório para critérios de aceite (tabela criterios)."""

from __future__ import annotations

import pandas as pd
from supabase import Client

from app.config import CRITERIOS_COLUMNS, CRITERIOS_DB_FIELDS
from app.repositories.base import rows_to_dataframe, sync_child_records
from app.services.qa_logic import compute_next_auto_id, sanitize_criteria_rows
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


def create_empty_criterion(client: Client, exec_id: int) -> str:
    """Gera o próximo CA-XXX válido no ciclo e insere critério inicial Pendente."""

    def _create() -> str:
        existing_resp = (
            client.table("criterios")
            .select("crit_id")
            .eq("exec_id", exec_id)
            .execute()
        )
        existing_ids = [r.get("crit_id") for r in (existing_resp.data or [])]
        next_id = compute_next_auto_id("CA", existing_ids)
        client.table("criterios").insert(
            {"exec_id": exec_id, "crit_id": next_id, "status": "Pendente"}
        ).execute()
        return next_id

    return execute_query("criar critério de aceite", _create)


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
