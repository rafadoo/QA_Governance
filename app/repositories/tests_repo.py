"""Repositório para casos de teste (tabela casos_teste)."""

from __future__ import annotations

import pandas as pd
from typing import Any, Sequence

from supabase import Client

from app.config import STATUS_OPCOES, TESTES_COLUMNS, TESTES_DB_FIELDS
from app.repositories.base import import_child_records_batch, rows_to_dataframe, sync_child_records
from app.services.qa_logic import (
    build_cloned_test_rows,
    clean_text,
    clean_trimmed,
    compute_next_auto_id,
    sanitize_test_rows,
    validate_non_empty,
)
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


def create_test(
    client: Client,
    exec_id: int,
    *,
    funcionalidade: str = "",
    titulo: str = "",
    passos: str = "",
    esperado: str = "",
    status: str = "Pendente",
    observacao: str = "",
    require_title: bool = False,
) -> str:
    """Gera o próximo CT-XXX válido no ciclo e insere caso de teste com payload inicial."""
    clean_title = (
        validate_non_empty(titulo, "Título")
        if require_title
        else clean_text(titulo, "")
    )
    payload = {
        "exec_id": exec_id,
        "funcionalidade": clean_text(funcionalidade, ""),
        "titulo": clean_title,
        "passos": clean_text(passos, ""),
        "esperado": clean_text(esperado, ""),
        "status": clean_trimmed(status, "Pendente"),
        "observacao": clean_text(observacao, ""),
    }

    def _create() -> str:
        existing_resp = (
            client.table("casos_teste")
            .select("test_id")
            .eq("exec_id", exec_id)
            .execute()
        )
        existing_ids = [r.get("test_id") for r in (existing_resp.data or [])]
        next_id = compute_next_auto_id("CT", existing_ids)
        client.table("casos_teste").insert({"test_id": next_id, **payload}).execute()
        return next_id

    return execute_query("criar caso de teste", _create)


def create_empty_test(client: Client, exec_id: int) -> str:
    """Gera o próximo CT-XXX válido no ciclo e insere caso de teste Pendente."""
    return create_test(client, exec_id, status="Pendente")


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


def clone_tests(
    client: Client,
    source_exec_id: int,
    test_ids: Sequence[str],
    dest_exec_id: int | None = None,
    *,
    reset_execution: bool = True,
) -> list[str]:
    """Clona casos de teste selecionados para o mesmo ciclo ou para outro ciclo."""
    selected_ids = [clean_trimmed(tid) for tid in test_ids if clean_trimmed(tid)]
    if not selected_ids:
        raise ValueError("Selecione ao menos um caso de teste para clonar.")

    target_exec_id = dest_exec_id if dest_exec_id is not None else source_exec_id

    def _clone() -> list[str]:
        source_resp = (
            client.table("casos_teste")
            .select(", ".join(TESTES_DB_FIELDS))
            .eq("exec_id", source_exec_id)
            .in_("test_id", selected_ids)
            .order("test_id", desc=False)
            .execute()
        )
        source_rows = source_resp.data or []
        if not source_rows:
            raise ValueError("Nenhum dos casos de teste selecionados foi encontrado no ciclo de origem.")

        dest_resp = (
            client.table("casos_teste")
            .select("test_id")
            .eq("exec_id", target_exec_id)
            .execute()
        )
        existing_dest_ids = [r.get("test_id") for r in (dest_resp.data or [])]
        cloned_rows = build_cloned_test_rows(
            source_rows=source_rows,
            dest_exec_id=target_exec_id,
            existing_dest_ids=existing_dest_ids,
            reset_execution=reset_execution,
        )
        client.table("casos_teste").insert(cloned_rows).execute()
        return [row["test_id"] for row in cloned_rows]

    return execute_query("clonar casos de teste", _clone)


def import_tests_batch(
    client: Client,
    exec_id: int,
    to_insert: list[dict[str, Any]],
    to_update: list[dict[str, Any]],
) -> dict[str, int]:
    """Importa casos de teste em lote (inserção e atualização não destrutiva)."""
    return import_child_records_batch(
        client=client,
        table="casos_teste",
        exec_id=exec_id,
        key_field="test_id",
        to_insert=to_insert,
        to_update=to_update,
        operation_label="importar casos de teste em lote",
    )


def update_test_execution(
    client: Client,
    exec_id: int,
    test_id: str,
    *,
    status: str,
    observacao: str = "",
) -> None:
    """Atualiza pontualmente status e observação de um caso de teste sem tocar nos demais."""
    clean_id = validate_non_empty(test_id, "ID do Teste")
    clean_status = clean_trimmed(status, "Pendente")
    if clean_status not in STATUS_OPCOES:
        raise ValueError(f"Status inválido: '{clean_status}'.")

    payload = {
        "status": clean_status,
        "observacao": clean_text(observacao, ""),
    }

    def _update() -> None:
        (
            client.table("casos_teste")
            .update(payload)
            .eq("exec_id", exec_id)
            .eq("test_id", clean_id)
            .execute()
        )

    execute_query("atualizar execução do caso de teste", _update)
