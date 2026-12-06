"""Repositório para gestão de ciclos de execução (sprints) na tabela execucoes."""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any

import pandas as pd
from supabase import Client

from app.config import CRITERIOS_DB_FIELDS, TESTES_DB_FIELDS
from app.services.qa_logic import (
    build_cloned_criteria_rows,
    build_cloned_test_rows,
    validate_non_empty,
)
from app.supabase_client import RepositoryError, execute_query

logger = logging.getLogger(__name__)


def list_cycles(client: Client, user_id: Any, pode_ver_todos: bool) -> pd.DataFrame:
    """Lista ciclos ordenados deterministicamente conforme visibilidade do perfil."""

    def _fetch() -> list[dict]:
        query = client.table("execucoes").select("*")
        if not pode_ver_todos:
            query = query.eq("user_id", user_id)
        resp = query.order("id", desc=False).execute()
        return resp.data or []

    data = execute_query("carregar ciclos", _fetch)
    return pd.DataFrame(data)


def create_cycle(client: Client, user_id: Any, titulo: str) -> None:
    """Valida e cria um novo ciclo de execução na tabela execucoes."""
    clean_title = validate_non_empty(titulo, "Título do Novo Ciclo")

    def _insert() -> None:
        client.table("execucoes").insert(
            {
                "user_id": user_id,
                "titulo": clean_title,
                "data": datetime.now().strftime("%Y-%m-%d"),
            }
        ).execute()

    execute_query("criar ciclo", _insert)


def clone_cycle(
    client: Client,
    user_id: Any,
    source_exec_id: int,
    new_title: str,
    *,
    reset_execution: bool = True,
) -> tuple[int, dict[str, int]]:
    """Clona um ciclo com seus critérios e casos de teste (sem evidências) com compensação."""
    clean_title = validate_non_empty(new_title, "Título do Novo Ciclo")

    def _create_target_cycle() -> int:
        resp = (
            client.table("execucoes")
            .insert(
                {
                    "user_id": user_id,
                    "titulo": clean_title,
                    "data": datetime.now().strftime("%Y-%m-%d"),
                }
            )
            .execute()
        )
        rows = resp.data or []
        if not rows or rows[0].get("id") is None:
            raise RuntimeError("ID do novo ciclo não retornado pelo Supabase.")
        return int(rows[0]["id"])

    new_exec_id = execute_query("criar ciclo destino da clonagem", _create_target_cycle)

    try:
        crit_resp = (
            client.table("criterios")
            .select(", ".join(CRITERIOS_DB_FIELDS))
            .eq("exec_id", source_exec_id)
            .order("crit_id", desc=False)
            .execute()
        )
        source_crits = crit_resp.data or []

        test_resp = (
            client.table("casos_teste")
            .select(", ".join(TESTES_DB_FIELDS))
            .eq("exec_id", source_exec_id)
            .order("test_id", desc=False)
            .execute()
        )
        source_tests = test_resp.data or []

        crit_rows = build_cloned_criteria_rows(
            source_crits,
            new_exec_id,
            reset_execution=reset_execution,
        )
        test_rows = build_cloned_test_rows(
            source_tests,
            new_exec_id,
            existing_dest_ids=[],
            reset_execution=reset_execution,
        )

        if crit_rows:
            client.table("criterios").insert(crit_rows).execute()
        if test_rows:
            client.table("casos_teste").insert(test_rows).execute()

        return new_exec_id, {
            "criterios": len(crit_rows),
            "casos_teste": len(test_rows),
        }
    except Exception as exc:
        logger.exception(
            "Falha ao clonar registros filhos do ciclo %s para %s; iniciando compensação.",
            source_exec_id,
            new_exec_id,
        )
        for table_name, filter_col in (
            ("criterios", "exec_id"),
            ("casos_teste", "exec_id"),
            ("execucoes", "id"),
        ):
            try:
                client.table(table_name).delete().eq(filter_col, new_exec_id).execute()
            except Exception:
                logger.exception(
                    "Falha ao compensar remoção em %s para ciclo %s.",
                    table_name,
                    new_exec_id,
                )
        raise RepositoryError(
            "Não foi possível clonar o ciclo completo. Nenhuma cópia parcial foi mantida."
        ) from exc
