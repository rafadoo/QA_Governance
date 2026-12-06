"""Helpers compartilhados para consulta ordenada e sincronização segura de registros."""

from __future__ import annotations

from typing import Any, Sequence

import pandas as pd
from supabase import Client

from app.services.qa_logic import diff_records_by_key
from app.supabase_client import execute_query


def rows_to_dataframe(
    rows: list[dict[str, Any]],
    db_fields: Sequence[str],
    ui_columns: Sequence[str],
) -> pd.DataFrame:
    """Converte registros do Supabase em DataFrame com colunas padronizadas."""
    if not rows:
        return pd.DataFrame(columns=list(ui_columns))
    df = pd.DataFrame(rows)
    for field in db_fields:
        if field not in df.columns:
            df[field] = ""
    df = df[list(db_fields)].copy()
    df.columns = list(ui_columns)
    return df


def sync_child_records(
    client: Client,
    table: str,
    exec_id: int,
    key_field: str,
    db_fields: Sequence[str],
    target_rows: list[dict[str, Any]],
    operation_label: str,
) -> list[Any]:
    """Sincroniza registros filhos sem exclusão prévia destrutiva.

    Executa updates e inserts antes de remover itens deletados pelo usuário,
    retornando a lista de chaves removidas.
    """

    def _sync() -> list[Any]:
        select_cols = ", ".join(db_fields)
        existing_resp = (
            client.table(table)
            .select(select_cols)
            .eq("exec_id", exec_id)
            .execute()
        )
        existing_rows = existing_resp.data or []
        for row in existing_rows:
            row["exec_id"] = exec_id

        to_insert, to_update, keys_to_delete = diff_records_by_key(
            existing_rows=existing_rows,
            target_rows=target_rows,
            key_field=key_field,
        )

        for row in to_update:
            update_payload = {k: v for k, v in row.items() if k not in {"exec_id", key_field}}
            (
                client.table(table)
                .update(update_payload)
                .eq("exec_id", exec_id)
                .eq(key_field, row[key_field])
                .execute()
            )

        if to_insert:
            client.table(table).insert(to_insert).execute()

        if keys_to_delete:
            (
                client.table(table)
                .delete()
                .eq("exec_id", exec_id)
                .in_(key_field, keys_to_delete)
                .execute()
            )

        return keys_to_delete

    return execute_query(operation_label, _sync)


def import_child_records_batch(
    client: Client,
    table: str,
    exec_id: int,
    key_field: str,
    to_insert: list[dict[str, Any]],
    to_update: list[dict[str, Any]],
    operation_label: str,
) -> dict[str, int]:
    """Insere novos registros e atualiza existentes em lote sem exclusões."""

    def _apply() -> dict[str, int]:
        for row in to_update:
            update_payload = {k: v for k, v in row.items() if k not in {"exec_id", key_field}}
            (
                client.table(table)
                .update(update_payload)
                .eq("exec_id", exec_id)
                .eq(key_field, row[key_field])
                .execute()
            )
        if to_insert:
            client.table(table).insert(to_insert).execute()
        return {"inserted": len(to_insert), "updated": len(to_update)}

    return execute_query(operation_label, _apply)
