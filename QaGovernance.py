"""Ponto de entrada Streamlit do Sistema de Governança de QA."""

from __future__ import annotations

import inspect
import logging
from typing import Any, Callable

import streamlit as st

from app.config import APP_LAYOUT, APP_TITLE
from app.repositories.bugs_repo import fetch_bugs
from app.repositories.criteria_repo import fetch_criteria
from app.repositories.evidence_repo import fetch_evidences
from app.repositories.links_repo import fetch_links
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
from app.ui.tabs.evidences import render_evidences_tab
from app.ui.tabs.execution import render_execution_tab
from app.ui.tabs.export import render_export_tab

logging.basicConfig(level=logging.INFO)
st.set_page_config(page_title=APP_TITLE, layout=APP_LAYOUT)

_DASHBOARD_CONTEXT_PARAMS = ("df_crits", "links", "evidences", "cycle_meta", "cycles_df")


def _dashboard_accepts_context(renderer: Callable[..., None]) -> bool:
    """Indica se o renderizador do Dashboard aceita os parâmetros de contexto completo."""
    try:
        params = inspect.signature(renderer).parameters
    except (TypeError, ValueError):
        return False
    if any(param.kind == inspect.Parameter.VAR_KEYWORD for param in params.values()):
        return True
    return all(name in params for name in _DASHBOARD_CONTEXT_PARAMS)


def _render_dashboard(
    renderer: Callable[..., None],
    ciclo_ativo: str,
    df_testes: Any,
    df_bugs: Any,
    *,
    df_crits: Any,
    links: Any,
    evidences: Any,
    cycle_meta: Any,
    cycles_df: Any,
) -> None:
    """Renderiza o Dashboard com contexto completo ou degrada com aviso diagnóstico."""
    if _dashboard_accepts_context(renderer):
        renderer(
            ciclo_ativo,
            df_testes,
            df_bugs,
            df_crits=df_crits,
            links=links,
            evidences=evidences,
            cycle_meta=cycle_meta,
            cycles_df=cycles_df,
        )
        return

    st.warning(
        "O módulo do Dashboard está desatualizado em relação a esta versão do app. "
        "Exibindo a visão básica; reinicie/reimplante o Streamlit Cloud para "
        "restaurar o painel executivo completo."
    )
    renderer(ciclo_ativo, df_testes, df_bugs)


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

    active_cycle_meta = st.session_state.get("active_cycle_meta") or {
        "id": exec_id,
        "titulo": ciclo_ativo,
        "projeto": "",
        "status_ciclo": "Em Andamento",
        "data": "",
        "descricao": "",
    }
    cycles_df = st.session_state.get("cycles_df")

    projeto_label = str(active_cycle_meta.get("projeto") or "").strip()
    status_label = str(active_cycle_meta.get("status_ciclo") or "Em Andamento").strip()
    data_label = str(active_cycle_meta.get("data") or "").strip()
    header_parts = [f"**Status:** `{status_label}`"]
    if projeto_label:
        header_parts.insert(0, f"**Projeto:** {projeto_label}")
    if data_label:
        header_parts.append(f"**Data:** {data_label}")
    st.markdown(f"### {ciclo_ativo}")
    st.caption(" | ".join(header_parts))

    try:
        df_c = fetch_criteria(supabase, exec_id)
        df_t = fetch_tests(supabase, exec_id)
        df_bugs = fetch_bugs(supabase, exec_id)
        evidences = fetch_evidences(supabase, exec_id)
    except RepositoryError as exc:
        st.error(str(exc))
        return

    try:
        links = fetch_links(supabase, exec_id)
    except RepositoryError as exc:
        links = []
        st.warning(str(exc))

    tabs = st.tabs(
        ["Dashboard", "Critérios", "Execução", "Evidências", "Exportar", "Bugs"],
        key="main_tabs",
        on_change="rerun",
    )

    with tabs[0]:
        _render_dashboard(
            render_dashboard_tab,
            ciclo_ativo,
            df_t,
            df_bugs,
            df_crits=df_c,
            links=links,
            evidences=evidences,
            cycle_meta=active_cycle_meta,
            cycles_df=cycles_df,
        )

    with tabs[1]:
        render_criteria_tab(supabase, exec_id, ciclo_ativo, df_c, df_testes=df_t, links=links)

    with tabs[2]:
        render_execution_tab(
            supabase,
            exec_id,
            ciclo_ativo,
            df_t,
            available_cycles=st.session_state.get("available_cycles"),
            df_crits=df_c,
            links=links,
            evidences=evidences,
        )

    with tabs[3]:
        render_evidences_tab(supabase, exec_id, ciclo_ativo, df_t, evidences=evidences)

    with tabs[4]:
        render_export_tab(
            supabase,
            exec_id,
            ciclo_ativo,
            df_t,
            df_c,
            df_bugs=df_bugs,
            links=links,
            cycle_meta=active_cycle_meta,
        )

    with tabs[5]:
        render_bugs_tab(supabase, exec_id, ciclo_ativo, df_t, df_bugs)


if __name__ == "__main__":
    main()
