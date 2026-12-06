"""Ponto de entrada Streamlit do Sistema de Governança de QA."""

from __future__ import annotations

import logging

import streamlit as st

from app.config import APP_LAYOUT, APP_TITLE
from app.repositories.bugs_repo import fetch_bugs
from app.repositories.criteria_repo import fetch_criteria
from app.repositories.tests_repo import fetch_tests
from app.supabase_client import (
    RepositoryError,
    SecretsConfigError,
    SupabaseConnectionError,
    init_supabase_client,
)
from app.ui.login import render_login
from app.ui.sidebar import render_sidebar
from app.ui.tabs.bugs import render_bugs_tab
from app.ui.tabs.criteria import render_criteria_tab
from app.ui.tabs.dashboard import render_dashboard_tab
from app.ui.tabs.execution import render_execution_tab
from app.ui.tabs.export import render_export_tab

logging.basicConfig(level=logging.INFO)
st.set_page_config(page_title=APP_TITLE, layout=APP_LAYOUT)


def main() -> None:
    """Orquestra inicialização, autenticação, ciclo ativo e abas da aplicação."""
    try:
        supabase = init_supabase_client()
    except (SecretsConfigError, SupabaseConnectionError) as exc:
        st.error(str(exc))
        st.stop()

    if "user" not in st.session_state:
        st.session_state["user"] = None

    if st.session_state["user"] is None:
        render_login(supabase)
        st.stop()

    exec_id, ciclo_ativo = render_sidebar(supabase, st.session_state["user"])
    if exec_id is None or ciclo_ativo == "Nenhum":
        st.info("Crie ou selecione um ciclo de execução na barra lateral para começar.")
        return

    try:
        df_c = fetch_criteria(supabase, exec_id)
        df_t = fetch_tests(supabase, exec_id)
        df_bugs = fetch_bugs(supabase, exec_id)
    except RepositoryError as exc:
        st.error(str(exc))
        return

    tabs = st.tabs(["Dashboard", "Critérios", "Execução", "Exportar", "Bugs"])

    with tabs[0]:
        render_dashboard_tab(ciclo_ativo, df_t, df_bugs)

    with tabs[1]:
        render_criteria_tab(supabase, exec_id, ciclo_ativo, df_c)

    with tabs[2]:
        render_execution_tab(supabase, exec_id, ciclo_ativo, df_t)

    with tabs[3]:
        render_export_tab(supabase, exec_id, ciclo_ativo, df_t, df_c)

    with tabs[4]:
        render_bugs_tab(supabase, exec_id, ciclo_ativo, df_t, df_bugs)


if __name__ == "__main__":
    main()
