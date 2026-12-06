"""Aba de Critérios de Aceite."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from supabase import Client

from app.config import CRITERIA_TEMPLATES, PRIORIDADE_OPCOES, STATUS_OPCOES
from app.repositories.criteria_repo import (
    create_criterion,
    create_empty_criterion,
    import_criteria_batch,
    save_criteria,
)
from app.services.qa_logic import clean_trimmed, suggest_criterion_defaults
from app.supabase_client import RepositoryError
from app.ui.components.batch_importer import render_batch_import_section


def render_criteria_tab(
    client: Client,
    exec_id: int,
    ciclo_ativo: str,
    df_crits: pd.DataFrame,
) -> None:
    """Renderiza criação rápida, edição tabular e salvamento seguro de critérios de aceite."""
    st.subheader(f"Critérios de Aceite - {ciclo_ativo}")

    flash_key = f"flash_crit_{exec_id}"
    if flash_msg := st.session_state.pop(flash_key, None):
        st.success(flash_msg)

    col_fast, col_empty = st.columns([3, 1])
    with col_empty:
        if st.button("➕ Novo Critério", use_container_width=True):
            try:
                new_id = create_empty_criterion(client, exec_id)
                st.session_state[flash_key] = f"Critério {new_id} criado!"
                st.rerun()
            except RepositoryError as exc:
                st.error(str(exc))

    with col_fast:
        with st.expander("⚡ Criação Rápida (com Templates)"):
            template_names = list(CRITERIA_TEMPLATES.keys())
            selected_tpl = st.selectbox(
                "Template de Critério",
                options=template_names,
                key=f"crit_tpl_{exec_id}",
            )
            defaults = suggest_criterion_defaults(df_crits, selected_tpl)
            tpl_slug = selected_tpl.replace(" ", "_")

            with st.form(f"form_fast_crit_{exec_id}_{tpl_slug}"):
                c1, c2, c3 = st.columns(3)
                func_val = c1.text_input("Funcionalidade", value=defaults["Funcionalidade"])
                tipo_val = c2.text_input("Tipo", value=defaults["Tipo"])
                prio_idx = (
                    PRIORIDADE_OPCOES.index(defaults["Prioridade"])
                    if defaults["Prioridade"] in PRIORIDADE_OPCOES
                    else 1
                )
                prio_val = c3.selectbox("Prioridade", PRIORIDADE_OPCOES, index=prio_idx)
                resp_val = st.text_input("Responsável", value=defaults["Responsavel"])
                desc_val = st.text_area("Descrição do Critério *", value=defaults["Descricao"])

                if st.form_submit_button("Criar Critério Rápido", use_container_width=True):
                    try:
                        new_id = create_criterion(
                            client,
                            exec_id,
                            funcionalidade=func_val,
                            descricao=desc_val,
                            tipo=tipo_val,
                            prioridade=prio_val,
                            responsavel=resp_val,
                            require_description=True,
                        )
                        st.session_state[flash_key] = f"Critério {new_id} criado com sucesso!"
                        st.rerun()
                    except ValueError as exc:
                        st.warning(str(exc))
                    except RepositoryError as exc:
                        st.error(str(exc))

    existing_crit_ids = (
        [clean_trimmed(cid) for cid in df_crits["ID"].tolist() if clean_trimmed(cid)]
        if not df_crits.empty and "ID" in df_crits.columns
        else []
    )
    render_batch_import_section(
        client=client,
        exec_id=exec_id,
        kind="criteria",
        existing_ids=existing_crit_ids,
        apply_batch_fn=import_criteria_batch,
        flash_key=flash_key,
        title="📥 Importar Critérios em Lote (CSV / JSON / XLSX)",
    )

    ed_c = st.data_editor(
        df_crits,
        key=f"ed_c_{exec_id}",
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Status": st.column_config.SelectboxColumn("Status", options=STATUS_OPCOES),
            "Prioridade": st.column_config.SelectboxColumn("Prioridade", options=PRIORIDADE_OPCOES),
        },
    )

    if st.button("Salvar Critérios", use_container_width=True):
        try:
            save_criteria(client, exec_id, ed_c)
            st.success("Sincronizado!")
        except ValueError as exc:
            st.warning(str(exc))
        except RepositoryError as exc:
            st.error(str(exc))
