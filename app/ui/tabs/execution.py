"""Aba de Execução de Casos de Teste."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from supabase import Client

from app.config import STATUS_OPCOES
from app.repositories.tests_repo import create_empty_test, save_tests
from app.supabase_client import RepositoryError


def render_execution_tab(
    client: Client,
    exec_id: int,
    ciclo_ativo: str,
    df_testes: pd.DataFrame,
) -> None:
    """Renderiza criação, edição tabular e salvamento seguro dos casos de teste."""
    st.subheader(f"Casos de Teste - {ciclo_ativo}")
    if st.button("➕ Novo Caso de Teste"):
        try:
            create_empty_test(client, exec_id)
            st.rerun()
        except RepositoryError as exc:
            st.error(str(exc))

    ed_t = st.data_editor(
        df_testes,
        key=f"ed_t_{exec_id}",
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Status": st.column_config.SelectboxColumn("Status", options=STATUS_OPCOES),
        },
    )

    if st.button("Salvar Execução", use_container_width=True):
        try:
            orphaned_test_ids = save_tests(client, exec_id, ed_t)
            st.success("Sincronizado!")
            if orphaned_test_ids:
                joined = ", ".join(orphaned_test_ids)
                st.warning(
                    f"Atenção: os seguintes IDs removidos ou renomeados ainda possuem "
                    f"evidências vinculadas no ciclo: {joined}."
                )
        except ValueError as exc:
            st.warning(str(exc))
        except RepositoryError as exc:
            st.error(str(exc))
