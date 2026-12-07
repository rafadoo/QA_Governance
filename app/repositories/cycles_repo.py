"""Repositório para gestão de ciclos de execução (sprints) na tabela execucoes."""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any

import pandas as pd
from supabase import Client

from app.config import CICLO_STATUS_OPCOES, CRITERIOS_DB_FIELDS, TESTES_DB_FIELDS
from app.services.qa_logic import (
    build_cloned_criteria_rows,
    build_cloned_test_rows,
    clean_text,
    clean_trimmed,
    validate_non_empty,
)
from app.supabase_client import RepositoryError, execute_query

logger = logging.getLogger(__name__)

_META_COLUMNS = ("projeto", "status_ciclo", "descricao")


def _is_missing_metadata_column_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    mentions_col = any(col in msg for col in _META_COLUMNS)
    mentions_missing = any(
        token in msg for token in ("42703", "pgrst204", "does not exist", "could not find", "column")
    )
    return mentions_col and mentions_missing


def _is_missing_links_table_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "criterio_caso_vinculos" in msg and (
        "pgrst205" in msg or "42p01" in msg or "does not exist" in msg or "could not find" in msg
    )


def _normalize_cycle_status(status: Any) -> str:
    cleaned = clean_trimmed(status, "Em Andamento")
    return cleaned if cleaned in CICLO_STATUS_OPCOES else "Em Andamento"


def list_cycles(client: Client, user_id: Any, pode_ver_todos: bool) -> pd.DataFrame:
    """Lista ciclos em ordem determinística (ativos e mais recentes primeiro)."""

    def _fetch() -> list[dict]:
        query = client.table("execucoes").select("*")
        if not pode_ver_todos:
            query = query.eq("user_id", user_id)
        resp = query.order("id", desc=True).execute()
        return resp.data or []

    data = execute_query("carregar ciclos", _fetch)
    if not data:
        return pd.DataFrame(columns=["id", "user_id", "titulo", "data", *_META_COLUMNS])

    df = pd.DataFrame(data)
    if "projeto" not in df.columns:
        df["projeto"] = ""
    else:
        df["projeto"] = df["projeto"].apply(lambda v: clean_trimmed(v, ""))

    if "status_ciclo" not in df.columns:
        df["status_ciclo"] = "Em Andamento"
    else:
        df["status_ciclo"] = df["status_ciclo"].apply(_normalize_cycle_status)

    if "descricao" not in df.columns:
        df["descricao"] = ""
    else:
        df["descricao"] = df["descricao"].apply(lambda v: clean_text(v, ""))

    # Ativos antes de Arquivados mantendo ordem decrescente de id dentro de cada grupo
    df["_is_archived"] = df["status_ciclo"] == "Arquivado"
    if "id" in df.columns:
        df = df.sort_values(by=["_is_archived", "id"], ascending=[True, False], kind="mergesort")
    df = df.drop(columns=["_is_archived"]).reset_index(drop=True)
    return df


def create_cycle(
    client: Client,
    user_id: Any,
    titulo: str,
    *,
    projeto: str = "",
    status_ciclo: str = "Em Andamento",
    descricao: str = "",
) -> bool:
    """Valida e cria um novo ciclo em execucoes; retorna False se fallback sem metadados."""
    clean_title = validate_non_empty(titulo, "Título do Novo Ciclo")
    base_payload = {
        "user_id": user_id,
        "titulo": clean_title,
        "data": datetime.now().strftime("%Y-%m-%d"),
    }
    full_payload = {
        **base_payload,
        "projeto": clean_trimmed(projeto, ""),
        "status_ciclo": _normalize_cycle_status(status_ciclo),
        "descricao": clean_text(descricao, ""),
    }

    def _insert() -> bool:
        try:
            client.table("execucoes").insert(full_payload).execute()
            return True
        except Exception as exc:
            if _is_missing_metadata_column_error(exc):
                logger.warning("Colunas de metadados ausentes em execucoes; usando fallback básico.")
                client.table("execucoes").insert(base_payload).execute()
                return False
            raise

    return execute_query("criar ciclo", _insert)


def update_cycle(
    client: Client,
    exec_id: int,
    *,
    titulo: str,
    projeto: str = "",
    status_ciclo: str = "Em Andamento",
    descricao: str = "",
) -> bool:
    """Atualiza título e metadados de projeto/ciclo; retorna False se fallback básico."""
    clean_title = validate_non_empty(titulo, "Título do Ciclo")
    full_payload = {
        "titulo": clean_title,
        "projeto": clean_trimmed(projeto, ""),
        "status_ciclo": _normalize_cycle_status(status_ciclo),
        "descricao": clean_text(descricao, ""),
    }

    def _update() -> bool:
        try:
            client.table("execucoes").update(full_payload).eq("id", exec_id).execute()
            return True
        except Exception as exc:
            if _is_missing_metadata_column_error(exc):
                logger.warning("Colunas de metadados ausentes em execucoes; atualizando apenas título.")
                client.table("execucoes").update({"titulo": clean_title}).eq("id", exec_id).execute()
                return False
            raise

    return execute_query("atualizar metadados do ciclo", _update)


def clone_cycle(
    client: Client,
    user_id: Any,
    source_exec_id: int,
    new_title: str,
    *,
    reset_execution: bool = True,
) -> tuple[int, dict[str, int]]:
    """Clona um ciclo com critérios, casos de teste e vínculos N:N (sem evidências) com compensação."""
    clean_title = validate_non_empty(new_title, "Título do Novo Ciclo")

    def _create_target_cycle() -> int:
        source_meta: dict[str, Any] = {}
        try:
            src_resp = (
                client.table("execucoes")
                .select("*")
                .eq("id", source_exec_id)
                .limit(1)
                .execute()
            )
            if isinstance(getattr(src_resp, "data", None), list) and src_resp.data and isinstance(src_resp.data[0], dict):
                source_meta = src_resp.data[0]
        except Exception:
            source_meta = {}

        base_payload = {
            "user_id": user_id,
            "titulo": clean_title,
            "data": datetime.now().strftime("%Y-%m-%d"),
        }
        full_payload = {
            **base_payload,
            "projeto": clean_trimmed(source_meta.get("projeto"), ""),
            "status_ciclo": "Em Andamento",
            "descricao": clean_text(source_meta.get("descricao"), ""),
        }
        try:
            resp = client.table("execucoes").insert(full_payload).execute()
        except Exception as exc:
            if _is_missing_metadata_column_error(exc):
                resp = client.table("execucoes").insert(base_payload).execute()
            else:
                raise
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

        # Copiar vínculos N:N preservando mapeamento de test_id e crit_id
        link_rows: list[dict[str, Any]] = []
        source_links: list[dict[str, Any]] = []
        try:
            links_resp = (
                client.table("criterio_caso_vinculos")
                .select("crit_id, test_id")
                .eq("exec_id", source_exec_id)
                .execute()
            )
            raw_links = getattr(links_resp, "data", None)
            source_links = raw_links if isinstance(raw_links, list) else []
        except Exception as link_exc:
            if _is_missing_links_table_error(link_exc):
                source_links = []
            else:
                raise

        if source_links and crit_rows and test_rows:
            valid_crits = {row["crit_id"] for row in crit_rows}
            test_id_map = {
                clean_trimmed(src.get("test_id")): dst["test_id"]
                for src, dst in zip(source_tests, test_rows)
                if clean_trimmed(src.get("test_id"))
            }
            seen_pairs: set[tuple[str, str]] = set()
            for link in source_links:
                old_cid = clean_trimmed(link.get("crit_id"))
                old_tid = clean_trimmed(link.get("test_id"))
                new_tid = test_id_map.get(old_tid)
                if old_cid in valid_crits and new_tid and (old_cid, new_tid) not in seen_pairs:
                    seen_pairs.add((old_cid, new_tid))
                    link_rows.append(
                        {
                            "exec_id": new_exec_id,
                            "crit_id": old_cid,
                            "test_id": new_tid,
                        }
                    )
            if link_rows:
                client.table("criterio_caso_vinculos").insert(link_rows).execute()

        return new_exec_id, {
            "criterios": len(crit_rows),
            "casos_teste": len(test_rows),
            "vinculos": len(link_rows),
        }
    except Exception as exc:
        logger.exception(
            "Falha ao clonar registros filhos do ciclo %s para %s; iniciando compensação.",
            source_exec_id,
            new_exec_id,
        )
        for table_name, filter_col in (
            ("criterio_caso_vinculos", "exec_id"),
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
