"""Repositório para vínculos N:N entre critérios de aceite e casos de teste."""

from __future__ import annotations

from typing import Any, Sequence

from supabase import Client

from app.services.qa_logic import clean_trimmed, diff_link_targets, validate_non_empty
from app.supabase_client import RepositoryError, execute_query

_LINKS_TABLE = "criterio_caso_vinculos"


def _is_missing_links_table_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "criterio_caso_vinculos" in msg and (
        "pgrst205" in msg or "42p01" in msg or "does not exist" in msg or "could not find" in msg
    )


def fetch_links(client: Client, exec_id: int) -> list[dict[str, Any]]:
    """Lista vínculos N:N (exec_id, crit_id, test_id) do ciclo ativo."""

    def _fetch() -> list[dict[str, Any]]:
        try:
            resp = (
                client.table(_LINKS_TABLE)
                .select("exec_id, crit_id, test_id")
                .eq("exec_id", exec_id)
                .order("crit_id", desc=False)
                .order("test_id", desc=False)
                .execute()
            )
            return resp.data or []
        except Exception as exc:
            if _is_missing_links_table_error(exc):
                raise RepositoryError(
                    "Tabela 'criterio_caso_vinculos' não encontrada no Supabase. "
                    "Execute o script 'migrations/001_criterio_caso_vinculos.sql'."
                ) from exc
            raise

    return execute_query("carregar vínculos entre critérios e casos", _fetch)


def _sync_links_for_owner(
    client: Client,
    exec_id: int,
    *,
    owner_field: str,
    owner_value: str,
    owner_label: str,
    target_field: str,
    desired_targets: Sequence[str],
    operation_label: str,
) -> dict[str, int]:
    clean_owner = validate_non_empty(owner_value, owner_label)

    def _sync() -> dict[str, int]:
        try:
            existing_resp = (
                client.table(_LINKS_TABLE)
                .select(target_field)
                .eq("exec_id", exec_id)
                .eq(owner_field, clean_owner)
                .execute()
            )
            existing_targets = [
                clean_trimmed(row.get(target_field))
                for row in (existing_resp.data or [])
                if clean_trimmed(row.get(target_field))
            ]
            to_add, to_remove = diff_link_targets(existing_targets, desired_targets)

            if to_add:
                rows_to_insert = [
                    {
                        "exec_id": exec_id,
                        owner_field: clean_owner,
                        target_field: target,
                    }
                    for target in to_add
                ]
                client.table(_LINKS_TABLE).insert(rows_to_insert).execute()

            if to_remove:
                (
                    client.table(_LINKS_TABLE)
                    .delete()
                    .eq("exec_id", exec_id)
                    .eq(owner_field, clean_owner)
                    .in_(target_field, to_remove)
                    .execute()
                )

            return {"added": len(to_add), "removed": len(to_remove)}
        except Exception as exc:
            if _is_missing_links_table_error(exc):
                raise RepositoryError(
                    "Tabela 'criterio_caso_vinculos' não encontrada no Supabase. "
                    "Execute o script 'migrations/001_criterio_caso_vinculos.sql'."
                ) from exc
            raise

    return execute_query(operation_label, _sync)


def sync_links_for_criterion(
    client: Client,
    exec_id: int,
    crit_id: str,
    test_ids: Sequence[str],
) -> dict[str, int]:
    """Sincroniza vínculos N:N de um critério de aceite sem afetar outros critérios."""
    return _sync_links_for_owner(
        client=client,
        exec_id=exec_id,
        owner_field="crit_id",
        owner_value=crit_id,
        owner_label="ID do Critério",
        target_field="test_id",
        desired_targets=test_ids,
        operation_label="atualizar vínculos do critério",
    )


def sync_links_for_test(
    client: Client,
    exec_id: int,
    test_id: str,
    crit_ids: Sequence[str],
) -> dict[str, int]:
    """Sincroniza vínculos N:N de um caso de teste sem afetar outros casos."""
    return _sync_links_for_owner(
        client=client,
        exec_id=exec_id,
        owner_field="test_id",
        owner_value=test_id,
        owner_label="ID do Teste",
        target_field="crit_id",
        desired_targets=crit_ids,
        operation_label="atualizar vínculos do caso de teste",
    )
