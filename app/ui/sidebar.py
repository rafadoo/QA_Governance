"""Barra lateral para sessão do usuário, criação e seleção de ciclos de QA."""

from __future__ import annotations

from typing import Any

import streamlit as st
from supabase import Client

from app.repositories.cycles_repo import clone_cycle, create_cycle, list_cycles
from app.supabase_client import RepositoryError


def render_sidebar(client: Client, user: dict[str, Any]) -> tuple[int | None, str]:
    """Renderiza a barra lateral e retorna ``(exec_id, ciclo_titulo)`` do ciclo ativo."""
    with st.sidebar:
        st.subheader(f"👤 {user.get('nome', 'Usuário')}")
        if st.button("Sair"):
            st.session_state["user"] = None
            st.session_state.pop("pdf_final", None)
            st.session_state.pop("available_cycles", None)
            st.session_state.pop("evidence_view_context", None)
            st.rerun()

        if flash_cycle := st.session_state.pop("flash_sidebar_cycle", None):
            st.success(flash_cycle)

        with st.form("new_ciclo"):
            titulo_novo = st.text_input("Título do Novo Ciclo")
            if st.form_submit_button("Criar Ciclo", use_container_width=True):
                try:
                    create_cycle(client, user.get("id"), titulo_novo)
                    st.session_state["flash_sidebar_cycle"] = "Ciclo criado com sucesso!"
                    st.rerun()
                except ValueError as exc:
                    st.warning(str(exc))
                except RepositoryError as exc:
                    st.error(str(exc))

        try:
            df_execs = list_cycles(
                client,
                user_id=user.get("id"),
                pode_ver_todos=bool(user.get("pode_ver_todos")),
            )
        except RepositoryError as exc:
            st.error(str(exc))
            return None, "Nenhum"

        if df_execs.empty:
            st.session_state["available_cycles"] = []
            st.selectbox("Ciclo Ativo", ["Nenhum"])
            return None, "Nenhum"

        cycle_options = [
            (int(row["id"]), str(row["titulo"]))
            for _, row in df_execs.iterrows()
        ]
        st.session_state["available_cycles"] = cycle_options

        with st.expander("🧬 Clonar Ciclo Anterior"):
            with st.form("clone_ciclo"):
                source_cycle = st.selectbox(
                    "Ciclo de Origem",
                    options=cycle_options,
                    format_func=lambda item: f"{item[1]} (#{item[0]})"
                    if sum(1 for _, t in cycle_options if t == item[1]) > 1
                    else item[1],
                )
                clone_title = st.text_input(
                    "Título do Ciclo Clonado",
                    value=f"{source_cycle[1]} (Cópia)",
                )
                reset_exec = st.checkbox(
                    "Resetar status para Pendente e limpar observações",
                    value=True,
                )
                st.caption("Evidências do ciclo anterior não são copiadas.")
                if st.form_submit_button("Clonar Ciclo", use_container_width=True):
                    try:
                        new_id, counts = clone_cycle(
                            client=client,
                            user_id=user.get("id"),
                            source_exec_id=source_cycle[0],
                            new_title=clone_title,
                            reset_execution=reset_exec,
                        )
                        st.session_state["flash_sidebar_cycle"] = (
                            f"Ciclo #{new_id} clonado ({counts['criterios']} critérios, "
                            f"{counts['casos_teste']} casos)!"
                        )
                        st.rerun()
                    except ValueError as exc:
                        st.warning(str(exc))
                    except RepositoryError as exc:
                        st.error(str(exc))
        selected = st.selectbox(
            "Ciclo Ativo",
            options=cycle_options,
            format_func=lambda item: f"{item[1]} (#{item[0]})"
            if sum(1 for _, t in cycle_options if t == item[1]) > 1
            else item[1],
        )

        exec_id, ciclo_titulo = selected
        cached_pdf = st.session_state.get("pdf_final")
        if isinstance(cached_pdf, dict) and cached_pdf.get("exec_id") != exec_id:
            st.session_state.pop("pdf_final", None)
        cached_ev_ctx = st.session_state.get("evidence_view_context")
        if isinstance(cached_ev_ctx, dict) and cached_ev_ctx.get("exec_id") != exec_id:
            st.session_state.pop("evidence_view_context", None)

        return exec_id, ciclo_titulo
