"""Componente compartilhado de upload seguro de evidências para as abas Execução e Exportar."""

from __future__ import annotations

from typing import Sequence

import streamlit as st
from supabase import Client

from app.config import EVIDENCE_ALLOWED_TYPES
from app.repositories.evidence_repo import upload_and_link_evidence
from app.supabase_client import RepositoryError


def invalidate_cycle_pdf_cache(exec_id: int) -> None:
    """Invalida o relatório PDF em cache caso pertença ao ciclo ativo."""
    cached_pdf = st.session_state.get("pdf_final")
    if isinstance(cached_pdf, dict) and cached_pdf.get("exec_id") == exec_id:
        st.session_state.pop("pdf_final", None)


_invalidate_cycle_pdf_cache = invalidate_cycle_pdf_cache


def render_evidence_uploader(
    client: Client,
    exec_id: int,
    test_ids: Sequence[str],
    *,
    key_prefix: str,
    fixed_test_id: str | None = None,
    button_label: str = "Vincular ao Caso de Teste",
    flash_key: str | None = None,
) -> str | None:
    """Renderiza upload validado de evidência, invalida cache de PDF e recarrega ao salvar."""
    local_flash_key = f"flash_ev_upload_{key_prefix}_{exec_id}"
    if flash_key is None:
        if flash_msg := st.session_state.pop(local_flash_key, None):
            st.success(flash_msg)

    if not test_ids:
        st.info("Cadastre ao menos um caso de teste na aba 'Execução' para vincular evidências.")
        return None

    if fixed_test_id and fixed_test_id in test_ids:
        target = fixed_test_id
        st.caption(f"Caso de teste selecionado para evidência: **{target}**")
    else:
        target = st.selectbox(
            "ID do Teste",
            list(test_ids),
            key=f"{key_prefix}_target_{exec_id}",
        )

    img = st.file_uploader(
        "Upload de Evidência (PNG/JPEG até 5 MB)",
        type=list(EVIDENCE_ALLOWED_TYPES),
        key=f"{key_prefix}_file_{exec_id}",
    )
    if st.button(button_label, key=f"{key_prefix}_submit_{exec_id}"):
        if img is None:
            st.warning("Selecione uma imagem antes de vincular.")
            return None
        try:
            upload_and_link_evidence(
                client=client,
                exec_id=exec_id,
                test_id=target,
                filename=img.name,
                content=img.getvalue(),
                content_type=getattr(img, "type", None),
            )
            _invalidate_cycle_pdf_cache(exec_id)
            target_flash_key = flash_key or local_flash_key
            st.session_state[target_flash_key] = "Evidência salva no Storage!"
            st.rerun()
        except ValueError as exc:
            st.warning(str(exc))
        except RepositoryError as exc:
            st.error(str(exc))
    return None
