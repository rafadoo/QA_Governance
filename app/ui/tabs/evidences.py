"""Aba dedicada de consulta, filtro e visualização ampliada de evidências."""

from __future__ import annotations

from typing import Any, Callable

import pandas as pd
import requests
import streamlit as st
from supabase import Client

from app.config import STATUS_OPCOES
from app.repositories.evidence_repo import fetch_evidence_image_bytes
from app.services.qa_logic import clean_text, clean_trimmed
from app.ui.components.evidence_uploader import render_evidence_uploader


def _build_test_metadata(df_testes: pd.DataFrame) -> dict[str, dict[str, str]]:
    meta: dict[str, dict[str, str]] = {}
    if df_testes is None or df_testes.empty or "ID" not in df_testes.columns:
        return meta
    for _, row in df_testes.iterrows():
        tid = clean_trimmed(row.get("ID"))
        if tid:
            meta[tid] = {
                "Titulo": clean_text(row.get("Titulo"), ""),
                "Funcionalidade": clean_text(row.get("Funcionalidade"), ""),
                "Status": clean_trimmed(row.get("Status"), "Pendente"),
            }
    return meta


def render_evidences_tab(
    client: Client,
    exec_id: int,
    ciclo_ativo: str,
    df_testes: pd.DataFrame,
    evidences: list[dict[str, Any]] | None = None,
    http_get: Callable[..., Any] = requests.get,
) -> None:
    """Renderiza consulta contextual e visualização ampliada segura das evidências do ciclo."""
    st.subheader(f"Consulta de Evidências - {ciclo_ativo}")

    flash_key = f"flash_ev_{exec_id}"
    if flash_msg := st.session_state.pop(flash_key, None):
        st.success(flash_msg)

    evs_list = evidences if evidences is not None else []
    test_meta = _build_test_metadata(df_testes)

    test_ids_from_df = list(test_meta.keys())
    test_ids_from_evs = [
        clean_trimmed(ev.get("test_id"))
        for ev in evs_list
        if clean_trimmed(ev.get("test_id"))
    ]
    all_test_ids = list(dict.fromkeys([*test_ids_from_df, *test_ids_from_evs]))
    test_filter_options = ["Todos", *all_test_ids]

    filter_test_key = f"ev_filter_test_{exec_id}"
    filter_status_key = f"ev_filter_status_{exec_id}"

    # Consome contexto vindo da Execução Rápida preservando o caso selecionado
    ctx = st.session_state.get("evidence_view_context")
    if isinstance(ctx, dict) and ctx.get("exec_id") == exec_id:
        ctx_test_id = clean_trimmed(ctx.get("test_id"))
        if ctx_test_id and ctx_test_id in test_filter_options:
            st.session_state[filter_test_key] = ctx_test_id
        else:
            st.session_state[filter_test_key] = "Todos"
        st.session_state[filter_status_key] = "Todos"
        st.session_state.pop("evidence_view_context", None)

    c_test, c_status = st.columns(2)
    selected_test = c_test.selectbox(
        "Filtrar por Caso de Teste",
        options=test_filter_options,
        format_func=lambda tid: (
            f"{tid} — {test_meta[tid]['Titulo']}"
            if tid != "Todos" and test_meta.get(tid, {}).get("Titulo")
            else tid
        ),
        key=filter_test_key,
    )
    selected_status = c_status.selectbox(
        "Filtrar por Status do Caso",
        options=["Todos", *STATUS_OPCOES],
        key=filter_status_key,
    )

    filtered_evidences: list[dict[str, Any]] = []
    for ev in evs_list:
        tid = clean_trimmed(ev.get("test_id"))
        if selected_test != "Todos" and tid != selected_test:
            continue
        case_status = test_meta.get(tid, {}).get("Status", "Pendente")
        if selected_status != "Todos" and case_status != selected_status:
            continue
        filtered_evidences.append(ev)

    st.caption(f"Exibindo {len(filtered_evidences)} de {len(evs_list)} evidência(s) no ciclo.")

    with st.expander("➕ Enviar Nova Evidência", expanded=False):
        fixed_target = selected_test if selected_test != "Todos" and selected_test in test_ids_from_df else None
        render_evidence_uploader(
            client=client,
            exec_id=exec_id,
            test_ids=test_ids_from_df,
            key_prefix="ev_tab",
            fixed_test_id=fixed_target,
            button_label="Salvar Nova Evidência",
            flash_key=flash_key,
        )

    if not filtered_evidences:
        st.info("Nenhuma evidência encontrada para os filtros selecionados.")
        return

    for idx, ev in enumerate(filtered_evidences, start=1):
        tid = clean_trimmed(ev.get("test_id"), "Sem Caso")
        url = clean_text(ev.get("caminho"), "")
        ev_date = clean_trimmed(ev.get("data"), "")
        case_info = test_meta.get(tid, {})
        case_title = case_info.get("Titulo") or "(Caso não listado)"
        case_status = case_info.get("Status") or "Desconhecido"
        filename = url.rstrip("/").split("/")[-1].split("?")[0] or f"evidencia_{idx}"

        with st.container(border=True):
            st.markdown(f"**{tid}** — {case_title} (`{case_status}`)")
            meta_parts = [f"Arquivo: `{filename}`"]
            if ev_date:
                meta_parts.append(f"Data: {ev_date}")
            if url.lower().startswith(("http://", "https://")):
                meta_parts.append(f"[Abrir URL original]({url})")
            st.caption(" | ".join(meta_parts))

            try:
                img_bytes, canonical_mime = fetch_evidence_image_bytes(url, http_get=http_get)
                st.image(img_bytes, caption=f"{tid} — {filename}", use_container_width=True)
                dl_filename = filename if filename.startswith(f"{tid}_") else f"{tid}_{filename}"
                ev_key_id = ev.get("id") if ev.get("id") is not None else idx
                st.download_button(
                    "Baixar Evidência",
                    data=img_bytes,
                    file_name=dl_filename,
                    mime=canonical_mime,
                    key=f"ev_tab_dl_{exec_id}_{ev_key_id}",
                )
            except Exception as exc:
                st.warning(
                    f"Anexo legado indisponível ou inválido para exibição segura ({filename}): {exc}"
                )
