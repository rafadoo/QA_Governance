"""Repositório para gestão de ciclos de execução (sprints) na tabela execucoes."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
from supabase import Client

from app.services.qa_logic import validate_non_empty
from app.supabase_client import execute_query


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
