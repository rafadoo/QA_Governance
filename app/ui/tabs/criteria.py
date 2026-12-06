"""Aba de Critérios de Aceite."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from supabase import Client

from app.config import PRIORIDADE_OPCOES, STATUS_OPCOES
from app.repositories.criteria_repo import create_empty_criterion, save_criteria
from app.supabase_client import RepositoryError


def render_criteria_tab(
    client: Client,
    exec_id: int,
    ciclo_ativo: str,
    df_crits: pd.DataFrame,
) -> None:
    """Renderiza criação, edição tabular e salvamento seguro de critérios de aceite."""
    st.subheader(f"Critérios de Aceite - {ciclo_ativo}")
    if st.button("➕ Novo Critério"):
        try:
            create_empty_criterion(client, exec_id)
            st.rerun()
        except RepositoryError as exc:
            st.error(str(exc))

    ed_c = st.data_editor(
        df_crits,
        key=f"ed_c_{exec_id}",
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Status": st.column_config.SelectboxColumn("Status", options=STATUS_OPCOES),
            "Prioridade": st.column_config.SelectboxColumn("Prioridade", options=PRIORIDADE_OPCOES),
        },
    )

    if st.button("Salvar Critérios", use_container_width=True):
        try:
            save_criteria(client, exec_id, ed_c)
            st.success("Sincronizado!")
        except ValueError as exc:
            st.warning(str(exc))
        except RepositoryError as exc:
            st.error(str(exc))
