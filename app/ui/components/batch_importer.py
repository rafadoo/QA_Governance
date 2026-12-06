"""Componente compartilhado de importação em lote (CSV, JSON e XLSX) com pré-visualização."""

from __future__ import annotations

from typing import Callable, Iterable

import streamlit as st
from supabase import Client

from app.services.importers import DuplicateStrategy, ImportKind, parse_import_file
from app.supabase_client import RepositoryError

_STRATEGY_OPTIONS: list[tuple[DuplicateStrategy, str]] = [
    ("skip", "Ignorar duplicados"),
    ("overwrite", "Atualizar existentes"),
    ("rename", "Gerar novos IDs"),
]


def render_batch_import_section(
    client: Client,
    exec_id: int,
    *,
    kind: ImportKind,
    existing_ids: Iterable[str],
    apply_batch_fn: Callable[[Client, int, list[dict], list[dict]], dict[str, int]],
    flash_key: str,
    title: str,
) -> None:
    """Renderiza upload, pré-visualização, tratamento de duplicidades e confirmação em lote."""
    with st.expander(title):
        uploaded = st.file_uploader(
            "Arquivo (.csv, .json ou .xlsx)",
            type=["csv", "json", "xlsx"],
            key=f"import_file_{kind}_{exec_id}",
        )
        strategy_choice = st.selectbox(
            "Tratamento de IDs duplicados",
            options=_STRATEGY_OPTIONS,
            format_func=lambda item: item[1],
            key=f"import_strategy_{kind}_{exec_id}",
        )
        if uploaded is None:
            return

        result = parse_import_file(
            filename=uploaded.name,
            content=uploaded.getvalue(),
            kind=kind,
            exec_id=exec_id,
            existing_ids=existing_ids,
            duplicate_strategy=strategy_choice[0],
        )

        if result.errors:
            for err in result.errors:
                st.error(err)

        if not result.preview_df.empty:
            st.dataframe(result.preview_df, use_container_width=True, hide_index=True)
            st.caption(
                f"Resumo do lote — Inserir: {result.summary['to_insert']} | "
                f"Atualizar: {result.summary['to_update']} | "
                f"Ignorados: {result.summary['skipped']} | "
                f"Renomeados: {result.summary['renamed']}"
            )

        has_changes = bool(result.to_insert or result.to_update)
        if st.button(
            "Confirmar Importação",
            key=f"import_confirm_{kind}_{exec_id}",
            disabled=bool(result.errors) or not has_changes,
            use_container_width=True,
        ):
            try:
                counts = apply_batch_fn(client, exec_id, result.to_insert, result.to_update)
                cached_pdf = st.session_state.get("pdf_final")
                if isinstance(cached_pdf, dict) and cached_pdf.get("exec_id") == exec_id:
                    st.session_state.pop("pdf_final", None)
                st.session_state[flash_key] = (
                    f"Importação concluída: {counts['inserted']} inseridos, "
                    f"{counts['updated']} atualizados ({result.summary['skipped']} ignorados)."
                )
                st.rerun()
            except RepositoryError as exc:
                st.error(str(exc))
