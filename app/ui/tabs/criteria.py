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
from app.repositories.links_repo import sync_links_for_criterion
from app.services.qa_logic import (
    build_criteria_coverage_df,
    clean_trimmed,
    filter_unlinked_criteria,
    suggest_criterion_defaults,
)
from app.supabase_client import RepositoryError
from app.ui.components.batch_importer import render_batch_import_section
from app.ui.components.evidence_uploader import invalidate_cycle_pdf_cache
from app.ui.components.state_sync import sync_widget_state


def render_criteria_tab(
    client: Client,
    exec_id: int,
    ciclo_ativo: str,
    df_crits: pd.DataFrame,
    df_testes: pd.DataFrame | None = None,
    links: list[dict] | None = None,
) -> None:
    """Renderiza criação rápida, cobertura N:N, edição tabular e salvamento seguro de critérios."""
    st.subheader(f"Critérios de Aceite - {ciclo_ativo}")

    flash_key = f"flash_crit_{exec_id}"
    if flash_msg := st.session_state.pop(flash_key, None):
        st.success(flash_msg)

    col_fast, col_empty = st.columns([3, 1])
    with col_empty:
        if st.button("➕ Novo Critério", use_container_width=True):
            try:
                new_id = create_empty_criterion(client, exec_id)
                invalidate_cycle_pdf_cache(exec_id)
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
                        invalidate_cycle_pdf_cache(exec_id)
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

    if not df_crits.empty:
        links_list = links if links is not None else []
        tests_df = df_testes if df_testes is not None else pd.DataFrame()
        coverage_df = build_criteria_coverage_df(df_crits, tests_df, links_list)

        total_crits = len(coverage_df)
        covered_count = int((coverage_df["Qtd_Casos"] > 0).sum()) if total_crits else 0
        uncovered_count = total_crits - covered_count
        ready_count = int((coverage_df["Status_Cobertura"] == "OK").sum()) if total_crits else 0
        risk_count = (
            int(coverage_df["Status_Cobertura"].isin(["Falha", "Bloqueado"]).sum())
            if total_crits
            else 0
        )

        m1, m2, m3 = st.columns(3)
        m1.metric("Critérios Cobertos", f"{covered_count}/{total_crits}")
        m2.metric("Sem Vínculo", uncovered_count)
        m3.metric("Prontos (OK) / Em Risco", f"{ready_count} OK | {risk_count} Falha/Bloq.")
        st.caption(
            f"Cobertura do ciclo: {covered_count}/{total_crits} critérios vinculados "
            f"({uncovered_count} sem vínculo)."
        )

        with st.expander("🔗 Cobertura e Vínculos com Casos de Teste (N:N)", expanded=False):
            only_unlinked = st.checkbox(
                "Somente sem vínculo",
                key=f"crit_only_unlinked_{exec_id}",
            )
            display_cov = coverage_df
            if only_unlinked:
                unlinked_ids = set(filter_unlinked_criteria(df_crits, links_list)["ID"].tolist())
                display_cov = coverage_df[coverage_df["ID"].isin(unlinked_ids)].reset_index(drop=True)

            if display_cov.empty:
                st.info("Todos os critérios deste ciclo possuem ao menos um caso de teste vinculado.")
            else:
                st.dataframe(display_cov, use_container_width=True, hide_index=True)

            if existing_crit_ids:
                test_ids_opts = (
                    [clean_trimmed(tid) for tid in tests_df["ID"].tolist() if clean_trimmed(tid)]
                    if not tests_df.empty and "ID" in tests_df.columns
                    else []
                )
                selected_crit = st.selectbox(
                    "Critério para Vincular",
                    options=existing_crit_ids,
                    key=f"crit_link_target_{exec_id}",
                )
                current_linked_tests = [
                    clean_trimmed(item.get("test_id"))
                    for item in links_list
                    if clean_trimmed(item.get("crit_id")) == selected_crit
                    and clean_trimmed(item.get("test_id"))
                ]
                all_test_options = list(dict.fromkeys([*test_ids_opts, *current_linked_tests]))
                if not all_test_options:
                    st.caption("Cadastre casos de teste na aba 'Execução' para criar vínculos.")
                else:
                    crit_links_key = f"crit_link_tests_{exec_id}_{selected_crit}"
                    sync_widget_state(
                        crit_links_key,
                        list(current_linked_tests),
                        tuple(sorted(current_linked_tests)),
                    )
                    chosen_tests = st.multiselect(
                        "Casos de Teste Vinculados",
                        options=all_test_options,
                        key=crit_links_key,
                    )
                    if st.button(
                        "Salvar Vínculos do Critério",
                        key=f"crit_link_save_{exec_id}_{selected_crit}",
                        use_container_width=True,
                    ):
                        try:
                            diff_counts = sync_links_for_criterion(
                                client=client,
                                exec_id=exec_id,
                                crit_id=selected_crit,
                                test_ids=chosen_tests,
                            )
                            invalidate_cycle_pdf_cache(exec_id)
                            st.session_state[flash_key] = (
                                f"Vínculos de {selected_crit} atualizados "
                                f"(+{diff_counts['added']} / -{diff_counts['removed']})."
                            )
                            st.rerun()
                        except ValueError as exc:
                            st.warning(str(exc))
                        except RepositoryError as exc:
                            st.error(str(exc))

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
            invalidate_cycle_pdf_cache(exec_id)
            st.session_state[flash_key] = "Sincronizado!"
            st.rerun()
        except ValueError as exc:
            st.warning(str(exc))
        except RepositoryError as exc:
            st.error(str(exc))
