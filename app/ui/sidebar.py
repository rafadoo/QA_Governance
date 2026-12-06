"""Barra lateral para sessão do usuário, criação e seleção de ciclos de QA."""

from __future__ import annotations

from typing import Any

import streamlit as st
from supabase import Client

from app.repositories.cycles_repo import create_cycle, list_cycles
from app.supabase_client import RepositoryError


def render_sidebar(client: Client, user: dict[str, Any]) -> tuple[int | None, str]:
    """Renderiza a barra lateral e retorna ``(exec_id, ciclo_titulo)`` do ciclo ativo."""
    with st.sidebar:
        st.subheader(f"👤 {user.get('nome', 'Usuário')}")
        if st.button("Sair"):
            st.session_state["user"] = None
            st.session_state.pop("pdf_final", None)
            st.rerun()

        with st.form("new_ciclo"):
            titulo_novo = st.text_input("Título do Novo Ciclo")
            if st.form_submit_button("Criar Ciclo", use_container_width=True):
                try:
                    create_cycle(client, user.get("id"), titulo_novo)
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
            st.selectbox("Ciclo Ativo", ["Nenhum"])
            return None, "Nenhum"

        cycle_options = [
            (int(row["id"]), str(row["titulo"]))
            for _, row in df_execs.iterrows()
        ]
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

        return exec_id, ciclo_titulo
