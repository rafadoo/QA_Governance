"""Barra lateral para sessão do usuário, gestão de projetos e seleção de ciclos de QA."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st
from supabase import Client

from app.config import CICLO_STATUS_OPCOES
from app.repositories.cycles_repo import clone_cycle, create_cycle, list_cycles, update_cycle
from app.services.qa_logic import clean_text, clean_trimmed
from app.supabase_client import RepositoryError
from app.ui.components.evidence_uploader import invalidate_cycle_pdf_cache


def _format_cycle_option(
    item: tuple[int, str],
    meta_by_id: dict[int, dict[str, Any]],
    duplicate_titles: set[str],
) -> str:
    exec_id, title = item
    meta = meta_by_id.get(exec_id, {})
    projeto = clean_trimmed(meta.get("projeto"), "")
    status = clean_trimmed(meta.get("status_ciclo"), "Em Andamento")

    label = f"[{projeto}] {title}" if projeto else title
    if status and status != "Em Andamento":
        label = f"{label} ({status})"
    if title in duplicate_titles:
        label = f"{label} #{exec_id}"
    return label


def render_sidebar(client: Client, user: dict[str, Any]) -> tuple[int | None, str]:
    """Renderiza a barra lateral e retorna ``(exec_id, ciclo_titulo)`` do ciclo ativo."""
    with st.sidebar:
        st.subheader(f"👤 {user.get('nome', 'Usuário')}")
        if st.button("Sair"):
            st.session_state["user"] = None
            st.session_state.pop("pdf_final", None)
            st.session_state.pop("available_cycles", None)
            st.session_state.pop("evidence_view_context", None)
            st.session_state.pop("active_cycle_meta", None)
            st.session_state.pop("cycles_df", None)
            st.rerun()

        if flash_cycle := st.session_state.pop("flash_sidebar_cycle", None):
            st.success(flash_cycle)
        if flash_warn := st.session_state.pop("flash_sidebar_warn", None):
            st.warning(flash_warn)

        with st.expander("➕ Novo Ciclo / Projeto", expanded=False):
            with st.form("new_ciclo"):
                titulo_novo = st.text_input("Título do Novo Ciclo")
                projeto_novo = st.text_input("Projeto / Produto (opcional)", placeholder="Ex: Portal B2B")
                status_novo = st.selectbox(
                    "Status Inicial",
                    options=CICLO_STATUS_OPCOES,
                    index=1,
                )
                desc_novo = st.text_area("Objetivo / Descrição (opcional)")
                if st.form_submit_button("Criar Ciclo", use_container_width=True):
                    try:
                        used_full = create_cycle(
                            client,
                            user.get("id"),
                            titulo_novo,
                            projeto=projeto_novo,
                            status_ciclo=status_novo,
                            descricao=desc_novo,
                        )
                        st.session_state["flash_sidebar_cycle"] = "Ciclo criado com sucesso!"
                        if not used_full:
                            st.session_state["flash_sidebar_warn"] = (
                                "Ciclo salvo com campos básicos. Execute 'migrations/002_ciclos_gestao_metadados.sql' "
                                "para persistir Projeto, Status e Descrição."
                            )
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

        st.session_state["cycles_df"] = df_execs

        if df_execs.empty:
            st.session_state["available_cycles"] = []
            st.session_state["active_cycle_meta"] = None
            st.selectbox("Ciclo Ativo", ["Nenhum"])
            return None, "Nenhum"

        all_options = [(int(row["id"]), str(row["titulo"])) for _, row in df_execs.iterrows()]
        st.session_state["available_cycles"] = all_options

        meta_by_id: dict[int, dict[str, Any]] = {}
        title_counts: dict[str, int] = {}
        for _, row in df_execs.iterrows():
            cid = int(row["id"])
            title = str(row["titulo"])
            title_counts[title] = title_counts.get(title, 0) + 1
            meta_by_id[cid] = {
                "id": cid,
                "titulo": title,
                "data": clean_trimmed(row.get("data"), ""),
                "projeto": clean_trimmed(row.get("projeto"), ""),
                "status_ciclo": clean_trimmed(row.get("status_ciclo"), "Em Andamento"),
                "descricao": clean_text(row.get("descricao"), ""),
            }
        duplicate_titles = {title for title, cnt in title_counts.items() if cnt > 1}

        cycle_search = st.text_input(
            "Buscar Ciclo / Projeto",
            placeholder="Filtrar por título ou projeto...",
            key="sidebar_cycle_search",
        )
        show_archived = st.checkbox(
            "Incluir ciclos arquivados",
            value=False,
            key="sidebar_show_archived",
        )

        df_filtered = df_execs.copy()
        if not show_archived and "status_ciclo" in df_filtered.columns:
            df_filtered = df_filtered[df_filtered["status_ciclo"] != "Arquivado"]
        query = clean_trimmed(cycle_search).lower()
        if query and not df_filtered.empty:
            mask = df_filtered.apply(
                lambda r: query in clean_text(r.get("titulo"), "").lower()
                or query in clean_text(r.get("projeto"), "").lower(),
                axis=1,
            )
            df_filtered = df_filtered[mask]

        if df_filtered.empty:
            st.session_state["active_cycle_meta"] = None
            st.info("Nenhum ciclo encontrado para os filtros atuais.")
            return None, "Nenhum"

        filtered_options = [(int(row["id"]), str(row["titulo"])) for _, row in df_filtered.iterrows()]
        selected = st.selectbox(
            "Ciclo Ativo",
            options=filtered_options,
            format_func=lambda item: _format_cycle_option(item, meta_by_id, duplicate_titles),
            key="sidebar_active_cycle",
        )

        exec_id, ciclo_titulo = selected
        active_meta = meta_by_id[exec_id]
        st.session_state["active_cycle_meta"] = active_meta

        meta_parts = [f"Status: **{active_meta['status_ciclo']}**"]
        if active_meta.get("projeto"):
            meta_parts.insert(0, f"Projeto: **{active_meta['projeto']}**")
        if active_meta.get("data"):
            meta_parts.append(f"Data: {active_meta['data']}")
        st.caption(" | ".join(meta_parts))

        with st.expander("⚙️ Gerir Ciclo Ativo", expanded=False):
            with st.form(f"edit_ciclo_{exec_id}"):
                edit_titulo = st.text_input("Título do Ciclo *", value=active_meta["titulo"])
                edit_projeto = st.text_input("Projeto / Produto", value=active_meta["projeto"])
                cur_status = active_meta["status_ciclo"]
                status_idx = (
                    CICLO_STATUS_OPCOES.index(cur_status)
                    if cur_status in CICLO_STATUS_OPCOES
                    else 1
                )
                edit_status = st.selectbox("Status do Ciclo", options=CICLO_STATUS_OPCOES, index=status_idx)
                edit_desc = st.text_area("Objetivo / Descrição", value=active_meta["descricao"])
                if st.form_submit_button("Salvar Metadados do Ciclo", use_container_width=True):
                    try:
                        used_full = update_cycle(
                            client=client,
                            exec_id=exec_id,
                            titulo=edit_titulo,
                            projeto=edit_projeto,
                            status_ciclo=edit_status,
                            descricao=edit_desc,
                        )
                        invalidate_cycle_pdf_cache(exec_id)
                        st.session_state["flash_sidebar_cycle"] = "Dados do ciclo atualizados!"
                        if not used_full:
                            st.session_state["flash_sidebar_warn"] = (
                                "Apenas o título foi atualizado. Execute 'migrations/002_ciclos_gestao_metadados.sql' "
                                "para habilitar Projeto, Status e Descrição."
                            )
                        st.rerun()
                    except ValueError as exc:
                        st.warning(str(exc))
                    except RepositoryError as exc:
                        st.error(str(exc))

        with st.expander("🧬 Clonar Ciclo Anterior"):
            with st.form("clone_ciclo"):
                source_cycle = st.selectbox(
                    "Ciclo de Origem",
                    options=all_options,
                    format_func=lambda item: _format_cycle_option(item, meta_by_id, duplicate_titles),
                )
                clone_title = st.text_input(
                    "Título do Ciclo Clonado",
                    value=f"{source_cycle[1]} (Cópia)",
                )
                reset_exec = st.checkbox(
                    "Resetar status para Pendente e limpar observações",
                    value=True,
                )
                st.caption("Critérios, casos e vínculos N:N são copiados; evidências não são copiadas.")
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
                            f"{counts['casos_teste']} casos, {counts.get('vinculos', 0)} vínculos)!"
                        )
                        st.rerun()
                    except ValueError as exc:
                        st.warning(str(exc))
                    except RepositoryError as exc:
                        st.error(str(exc))

        cached_pdf = st.session_state.get("pdf_final")
        if isinstance(cached_pdf, dict) and cached_pdf.get("exec_id") != exec_id:
            st.session_state.pop("pdf_final", None)
        cached_ev_ctx = st.session_state.get("evidence_view_context")
        if isinstance(cached_ev_ctx, dict) and cached_ev_ctx.get("exec_id") != exec_id:
            st.session_state.pop("evidence_view_context", None)

        return exec_id, ciclo_titulo
