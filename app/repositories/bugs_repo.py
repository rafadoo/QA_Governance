"""Repositório para gestão de defeitos (tabela bugs)."""

from __future__ import annotations

from typing import Any

import pandas as pd
from supabase import Client

from app.config import BUGS_COLUMNS
from app.services.qa_logic import (
    clean_text,
    clean_trimmed,
    compute_integration_status,
    validate_non_empty,
)
from app.supabase_client import execute_query


def fetch_bugs(client: Client, exec_id: int) -> pd.DataFrame:
    """Busca todos os bugs do ciclo ativo em ordem determinística."""

    def _fetch() -> list[dict[str, Any]]:
        resp = (
            client.table("bugs")
            .select("*")
            .eq("exec_id", exec_id)
            .order("id", desc=False)
            .execute()
        )
        return resp.data or []

    rows = execute_query("carregar bugs do ciclo", _fetch)
    if not rows:
        return pd.DataFrame(columns=BUGS_COLUMNS)
    df = pd.DataFrame(rows)
    for col in BUGS_COLUMNS:
        if col not in df.columns:
            df[col] = ""
    return df


def create_bug(
    client: Client,
    exec_id: int,
    titulo: str,
    funcionalidade: str,
    descricao: str,
    aplicacao: str,
    ambiente: str,
    prioridade: str,
) -> None:
    """Valida campos obrigatórios e registra um novo bug vinculado ao ciclo."""
    clean_title = validate_non_empty(titulo, "Título do Bug")

    payload = {
        "exec_id": exec_id,
        "titulo": clean_title,
        "funcionalidade": clean_trimmed(funcionalidade, "Geral"),
        "descricao": clean_text(descricao, ""),
        "aplicacao": clean_trimmed(aplicacao, ""),
        "ambiente": clean_trimmed(ambiente, "Desenvolvimento"),
        "prioridade": clean_trimmed(prioridade, "Media"),
        "status": "Novo",
        "id_externo": "",
        "status_integracao": "Nao Integrado",
    }

    def _insert() -> None:
        client.table("bugs").insert(payload).execute()

    execute_query("registrar bug", _insert)


def update_bugs(client: Client, df_edited: pd.DataFrame) -> None:
    """Atualiza bugs editados calculando status_integracao com segurança contra NaN."""
    if df_edited is None or df_edited.empty:
        return

    def _update_all() -> None:
        for _, row in df_edited.iterrows():
            bug_id = row.get("id")
            if pd.isna(bug_id):
                continue
            ext_id = clean_trimmed(row.get("id_externo"), "")
            upd_data = {
                "titulo": validate_non_empty(row.get("titulo"), "Título do Bug"),
                "funcionalidade": clean_trimmed(row.get("funcionalidade"), "Geral"),
                "descricao": clean_text(row.get("descricao"), ""),
                "aplicacao": clean_trimmed(row.get("aplicacao"), ""),
                "ambiente": clean_trimmed(row.get("ambiente"), "Desenvolvimento"),
                "prioridade": clean_trimmed(row.get("prioridade"), "Media"),
                "status": clean_trimmed(row.get("status"), "Novo"),
                "id_externo": ext_id,
                "status_integracao": compute_integration_status(ext_id),
            }
            client.table("bugs").update(upd_data).eq("id", int(bug_id)).execute()

    execute_query("atualizar bugs", _update_all)
