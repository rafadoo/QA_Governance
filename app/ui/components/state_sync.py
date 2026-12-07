"""Helpers para sincronização segura de widgets stateful com dados persistidos."""

from __future__ import annotations

from typing import Any

import streamlit as st


def sync_widget_state(widget_key: str, server_value: Any, server_signature: Any) -> None:
    """Atualiza ``st.session_state[widget_key]`` apenas quando o estado do servidor muda.

    Mantém edições locais não salvas enquanto ``server_signature`` permanecer igual à
    última assinatura sincronizada, evitando valores obsoletos após alterações em outra
    aba, grade tabular ou importação em lote.
    """
    sig_key = f"{widget_key}__synced_sig"
    if widget_key not in st.session_state or st.session_state.get(sig_key) != server_signature:
        st.session_state[widget_key] = list(server_value) if isinstance(server_value, list) else server_value
        st.session_state[sig_key] = server_signature
