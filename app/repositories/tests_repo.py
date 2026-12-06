"""Repositório para casos de teste (tabela casos_teste)."""

from __future__ import annotations

import pandas as pd
from supabase import Client

from app.config import TESTES_COLUMNS, TESTES_DB_FIELDS
from app.repositories.base import rows_to_dataframe, sync_child_records
from app.services.qa_logic import compute_next_auto_id, sanitize_test_rows
from app.supabase_client import execute_query


def fetch_tests(client: Client, exec_id: int) -> pd.DataFrame:
    """Busca casos de teste do ciclo ativo ordenados por test_id."""

    def _fetch() -> list[dict]:
        resp = (
            client.table("casos_teste")
            .select(", ".join(TESTES_DB_FIELDS))
            .eq("exec_id", exec_id)
            .order("test_id", desc=False)
            .execute()
        )
        return resp.data or []

    rows = execute_query("carregar casos de teste", _fetch)
    return rows_to_dataframe(rows, TESTES_DB_FIELDS, TESTES_COLUMNS)


def create_empty_test(client: Client, exec_id: int) -> str:
    """Gera o próximo CT-XXX válido no ciclo e insere caso de teste Pendente."""

    def _create() -> str:
        existing_resp = (
            client.table("casos_teste")
            .select("test_id")
            .eq("exec_id", exec_id)
            .execute()
        )
        existing_ids = [r.get("test_id") for r in (existing_resp.data or [])]
        next_id = compute_next_auto_id("CT", existing_ids)
        client.table("casos_teste").insert(
            {"exec_id": exec_id, "test_id": next_id, "status": "Pendente"}
        ).execute()
        return next_id

    return execute_query("criar caso de teste", _create)


def save_tests(client: Client, exec_id: int, df_edited: pd.DataFrame) -> list[str]:
    """Valida, sanitiza e sincroniza casos de teste.

    Retorna eventuais test_ids removidos/renomeados que possuam evidências vinculadas.
    """
    target_rows = sanitize_test_rows(df_edited, exec_id)
    removed_ids = sync_child_records(
        client=client,
        table="casos_teste",
        exec_id=exec_id,
        key_field="test_id",
        db_fields=TESTES_DB_FIELDS,
        target_rows=target_rows,
        operation_label="salvar casos de teste",
    )

    if not removed_ids:
        return []

    def _check_orphaned_evidences() -> list[str]:
        ev_resp = (
            client.table("evidencias")
            .select("test_id")
            .eq("exec_id", exec_id)
            .in_("test_id", removed_ids)
            .execute()
        )
        return sorted({r["test_id"] for r in (ev_resp.data or []) if r.get("test_id")})

    return execute_query("verificar evidências associadas aos testes removidos", _check_orphaned_evidences)
