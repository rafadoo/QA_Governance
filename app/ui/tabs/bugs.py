"""Aba de Gestão de Bugs e rastreamento de integração externa."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from supabase import Client

from app.config import AMBIENTE_OPCOES, BUG_STATUS_OPCOES, PRIORIDADE_OPCOES
from app.repositories.bugs_repo import create_bug, update_bugs
from app.services.qa_logic import clean_trimmed
from app.supabase_client import RepositoryError


def _build_functionality_options(df_testes: pd.DataFrame) -> list[str]:
    """Retorna lista limpa de módulos com fallback garantido para 'Geral'."""
    modules: list[str] = []
    if not df_testes.empty and "Funcionalidade" in df_testes.columns:
        for val in df_testes["Funcionalidade"].tolist():
            cleaned = clean_trimmed(val)
            if cleaned and cleaned not in modules:
                modules.append(cleaned)
    if "Geral" not in modules:
        modules.append("Geral")
    return modules


def render_bugs_tab(
    client: Client,
    exec_id: int,
    ciclo_ativo: str,
    df_testes: pd.DataFrame,
    df_bugs: pd.DataFrame,
) -> None:
    """Renderiza reporte de novos bugs e edição em grade reutilizando df_bugs."""
    st.subheader(f"Gestão de Bugs - {ciclo_ativo}")
    func_options = _build_functionality_options(df_testes)

    with st.expander("➕ Reportar Novo Bug"):
        with st.form("form_bug"):
            col1, col2 = st.columns(2)
            b_titulo = col1.text_input("Título do Bug")
            b_func = col2.selectbox("Funcionalidade (Módulo)", func_options)
            b_desc = st.text_area("Descrição Detalhada / Passos para Reproduzir")

            c3, c4, c5 = st.columns(3)
            b_app = c3.text_input("Aplicação", placeholder="Ex: App Android, Site...")
            b_amb = c4.selectbox("Ambiente", AMBIENTE_OPCOES)
            b_prio = c5.selectbox("Prioridade", PRIORIDADE_OPCOES)

            if st.form_submit_button("Registrar Bug", use_container_width=True):
                try:
                    create_bug(
                        client=client,
                        exec_id=exec_id,
                        titulo=b_titulo,
                        funcionalidade=b_func,
                        descricao=b_desc,
                        aplicacao=b_app,
                        ambiente=b_amb,
                        prioridade=b_prio,
                    )
                    st.success("Bug registrado com sucesso!")
                    st.rerun()
                except ValueError as exc:
                    st.warning(str(exc))
                except RepositoryError as exc:
                    st.error(str(exc))

    if not df_bugs.empty:
        st.write("### Lista de Defeitos")
        ed_bugs = st.data_editor(
            df_bugs,
            key=f"editor_bugs_{exec_id}",
            use_container_width=True,
            column_config={
                "id": None,
                "exec_id": None,
                "status": st.column_config.SelectboxColumn("Status", options=BUG_STATUS_OPCOES),
                "prioridade": st.column_config.SelectboxColumn("Prioridade", options=PRIORIDADE_OPCOES),
                "ambiente": st.column_config.SelectboxColumn("Ambiente", options=AMBIENTE_OPCOES),
                "funcionalidade": st.column_config.TextColumn("Funcionalidade"),
                "status_integracao": st.column_config.TextColumn("Status Integração", disabled=True),
                "id_externo": st.column_config.TextColumn("ID Externo (Jira/Azure)"),
            },
            hide_index=True,
        )

        if st.button("Salvar Alterações nos Bugs", use_container_width=True):
            try:
                update_bugs(client, ed_bugs)
                st.success("Bugs atualizados!")
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
            except RepositoryError as exc:
                st.error(str(exc))
    else:
        st.info("Nenhum bug reportado para este ciclo.")
