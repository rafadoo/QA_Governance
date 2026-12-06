"""Tela de autenticação do QA Governance."""

from __future__ import annotations

import streamlit as st
from supabase import Client

from app.repositories.auth_repo import authenticate_user
from app.supabase_client import RepositoryError


def render_login(client: Client) -> None:
    """Renderiza o formulário de login e atualiza st.session_state['user'] ao autenticar."""
    st.title("Login - QA Governance")
    with st.container(border=True):
        email = st.text_input("E-mail corporativo")
        password = st.text_input("Senha", type="password")
        if st.button("Acessar", use_container_width=True):
            try:
                user = authenticate_user(client, email, password)
            except ValueError as exc:
                st.warning(str(exc))
                return
            except RepositoryError as exc:
                st.error(str(exc))
                return

            if user is not None:
                st.session_state["user"] = user
                st.rerun()
            else:
                st.error("Acesso negado.")
