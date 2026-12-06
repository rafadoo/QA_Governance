"""Aba de Execução de Casos de Teste."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from supabase import Client

from app.config import AMBIENTE_OPCOES, PRIORIDADE_OPCOES, STATUS_OPCOES, TEST_TEMPLATES
from app.repositories.bugs_repo import create_bug
from app.repositories.tests_repo import (
    clone_tests,
    create_empty_test,
    create_test,
    import_tests_batch,
    save_tests,
    update_test_execution,
)
from app.services.qa_logic import (
    clean_text,
    clean_trimmed,
    filter_tests_df,
    merge_filtered_test_edits,
    suggest_test_defaults,
)
from app.supabase_client import RepositoryError
from app.ui.components.batch_importer import render_batch_import_section
from app.ui.components.evidence_uploader import _invalidate_cycle_pdf_cache, render_evidence_uploader


def render_execution_tab(
    client: Client,
    exec_id: int,
    ciclo_ativo: str,
    df_testes: pd.DataFrame,
    available_cycles: list[tuple[int, str]] | None = None,
) -> None:
    """Renderiza criação rápida, clonagem, edição tabular e salvamento seguro dos casos de teste."""
    st.subheader(f"Casos de Teste - {ciclo_ativo}")

    flash_key = f"flash_test_{exec_id}"
    if flash_msg := st.session_state.pop(flash_key, None):
        st.success(flash_msg)

    col_fast, col_empty = st.columns([3, 1])
    with col_empty:
        if st.button("➕ Novo Caso de Teste", use_container_width=True):
            try:
                new_id = create_empty_test(client, exec_id)
                st.session_state[flash_key] = f"Caso de teste {new_id} criado!"
                st.rerun()
            except RepositoryError as exc:
                st.error(str(exc))

    with col_fast:
        with st.expander("⚡ Criação Rápida (com Templates)"):
            template_names = list(TEST_TEMPLATES.keys())
            selected_tpl = st.selectbox(
                "Template de Caso de Teste",
                options=template_names,
                key=f"test_tpl_{exec_id}",
            )
            defaults = suggest_test_defaults(df_testes, selected_tpl)
            tpl_slug = selected_tpl.replace(" ", "_")

            with st.form(f"form_fast_test_{exec_id}_{tpl_slug}"):
                c1, c2 = st.columns(2)
                func_val = c1.text_input("Funcionalidade", value=defaults["Funcionalidade"])
                titulo_val = c2.text_input("Título do Caso *", value=defaults["Titulo"])
                passos_val = st.text_area("Passos", value=defaults["Passos"])
                esperado_val = st.text_area("Resultado Esperado", value=defaults["Esperado"])

                if st.form_submit_button("Criar Caso Rápido", use_container_width=True):
                    try:
                        new_id = create_test(
                            client,
                            exec_id,
                            funcionalidade=func_val,
                            titulo=titulo_val,
                            passos=passos_val,
                            esperado=esperado_val,
                            require_title=True,
                        )
                        st.session_state[flash_key] = f"Caso de teste {new_id} criado com sucesso!"
                        st.rerun()
                    except ValueError as exc:
                        st.warning(str(exc))
                    except RepositoryError as exc:
                        st.error(str(exc))

    test_ids = (
        [clean_trimmed(tid) for tid in df_testes["ID"].tolist() if clean_trimmed(tid)]
        if not df_testes.empty and "ID" in df_testes.columns
        else []
    )
    if test_ids:
        cycle_targets = available_cycles or st.session_state.get("available_cycles") or [(exec_id, ciclo_ativo)]
        if all(cid != exec_id for cid, _ in cycle_targets):
            cycle_targets = [(exec_id, ciclo_ativo), *cycle_targets]

        with st.expander("🧬 Clonar Casos de Teste"):
            with st.form(f"form_clone_tests_{exec_id}"):
                selected_ids = st.multiselect(
                    "Casos de Teste para Clonar",
                    options=test_ids,
                    key=f"clone_test_ids_{exec_id}",
                )
                dest_cycle = st.selectbox(
                    "Ciclo Destino",
                    options=cycle_targets,
                    format_func=lambda item: f"{item[1]} (Atual)" if item[0] == exec_id else f"{item[1]} (#{item[0]})",
                    key=f"clone_test_dest_{exec_id}",
                )
                reset_clone = st.checkbox(
                    "Resetar status para Pendente e limpar observações",
                    value=True,
                    key=f"clone_test_reset_{exec_id}",
                )
                if st.form_submit_button("Clonar Selecionados", use_container_width=True):
                    try:
                        created_ids = clone_tests(
                            client=client,
                            source_exec_id=exec_id,
                            test_ids=selected_ids,
                            dest_exec_id=dest_cycle[0],
                            reset_execution=reset_clone,
                        )
                        joined_ids = ", ".join(created_ids)
                        st.session_state[flash_key] = (
                            f"Casos clonados para '{dest_cycle[1]}': {joined_ids}."
                        )
                        st.rerun()
                    except ValueError as exc:
                        st.warning(str(exc))
                    except RepositoryError as exc:
                        st.error(str(exc))

    render_batch_import_section(
        client=client,
        exec_id=exec_id,
        kind="tests",
        existing_ids=test_ids,
        apply_batch_fn=import_tests_batch,
        flash_key=flash_key,
        title="📥 Importar Casos de Teste em Lote (CSV / JSON / XLSX)",
    )

    mod_options: list[str] = ["Todos"]
    if not df_testes.empty and "Funcionalidade" in df_testes.columns:
        for val in df_testes["Funcionalidade"].tolist():
            cleaned_mod = clean_trimmed(val)
            if cleaned_mod and cleaned_mod not in mod_options:
                mod_options.append(cleaned_mod)

    c_mod, c_stat, c_txt = st.columns([1, 1, 2])
    filter_mod = c_mod.selectbox(
        "Filtrar por Módulo",
        options=mod_options,
        key=f"exec_filter_mod_{exec_id}",
    )
    filter_status = c_stat.selectbox(
        "Filtrar por Status",
        options=["Todos", *STATUS_OPCOES],
        key=f"exec_filter_status_{exec_id}",
    )
    filter_text = c_txt.text_input(
        "Buscar Caso (ID, título, passos ou obs.)",
        key=f"exec_filter_text_{exec_id}",
    )

    df_filtered = filter_tests_df(
        df_testes,
        modulo=filter_mod,
        status=filter_status,
        search_text=filter_text,
    )
    is_filtered = (
        filter_mod != "Todos"
        or filter_status != "Todos"
        or bool(clean_trimmed(filter_text))
    )
    if not df_testes.empty:
        st.caption(f"Exibindo {len(df_filtered)} de {len(df_testes)} casos de teste.")

    filtered_ids = (
        [clean_trimmed(tid) for tid in df_filtered["ID"].tolist() if clean_trimmed(tid)]
        if not df_filtered.empty and "ID" in df_filtered.columns
        else []
    )

    if filtered_ids:
        labels_by_id = {
            clean_trimmed(row.get("ID")): (
                f"{clean_trimmed(row.get('ID'))} — "
                f"{clean_trimmed(row.get('Titulo'), '(Sem título)')} "
                f"[{clean_trimmed(row.get('Status'), 'Pendente')}]"
            )
            for _, row in df_filtered.iterrows()
            if clean_trimmed(row.get("ID"))
        }
        with st.expander("🚀 Execução Rápida (Status, Observação, Bug e Evidência)", expanded=False):
            selected_quick_id = st.selectbox(
                "Caso de Teste em Execução",
                options=filtered_ids,
                format_func=lambda tid: labels_by_id.get(tid, tid),
                key=f"quick_exec_id_{exec_id}",
            )
            sel_mask = df_filtered["ID"].apply(lambda v: clean_trimmed(v) == selected_quick_id)
            sel_row = df_filtered[sel_mask].iloc[0]

            cur_func = clean_text(sel_row.get("Funcionalidade"), "")
            cur_titulo = clean_text(sel_row.get("Titulo"), "")
            cur_passos = clean_text(sel_row.get("Passos"), "")
            cur_esperado = clean_text(sel_row.get("Esperado"), "")
            cur_status = clean_trimmed(sel_row.get("Status"), "Pendente")
            cur_obs = clean_text(sel_row.get("Observacao"), "")

            if cur_func or cur_passos or cur_esperado:
                st.caption(
                    f"**Módulo:** {cur_func or 'Geral'} | **Esperado:** {cur_esperado or '-'}"
                )
                if cur_passos:
                    st.text(cur_passos)

            status_idx = STATUS_OPCOES.index(cur_status) if cur_status in STATUS_OPCOES else 0
            c_qs, c_qo = st.columns([1, 2])
            quick_status = c_qs.selectbox(
                "Status do Caso",
                options=STATUS_OPCOES,
                index=status_idx,
                key=f"quick_status_{exec_id}_{selected_quick_id}",
            )
            quick_obs = c_qo.text_area(
                "Observação da Execução",
                value=cur_obs,
                key=f"quick_obs_{exec_id}_{selected_quick_id}",
            )
            if st.button(
                "Atualizar Status e Observação",
                key=f"quick_save_{exec_id}_{selected_quick_id}",
                use_container_width=True,
            ):
                try:
                    update_test_execution(
                        client,
                        exec_id,
                        selected_quick_id,
                        status=quick_status,
                        observacao=quick_obs,
                    )
                    _invalidate_cycle_pdf_cache(exec_id)
                    st.session_state[flash_key] = (
                        f"Caso {selected_quick_id} atualizado para '{quick_status}'!"
                    )
                    st.rerun()
                except ValueError as exc:
                    st.warning(str(exc))
                except RepositoryError as exc:
                    st.error(str(exc))

            if quick_status in {"Falha", "Bloqueado"} or cur_status in {"Falha", "Bloqueado"}:
                with st.expander("🐛 Registrar Bug para esta Falha", expanded=True):
                    default_desc = (
                        f"Caso: {selected_quick_id} - {cur_titulo}\n"
                        f"Passos:\n{cur_passos}\n\n"
                        f"Esperado:\n{cur_esperado}\n\n"
                        f"Observação:\n{quick_obs}"
                    ).strip()
                    with st.form(f"form_quick_bug_{exec_id}_{selected_quick_id}"):
                        cb1, cb2 = st.columns(2)
                        b_titulo = cb1.text_input(
                            "Título do Bug *",
                            value=f"[{selected_quick_id}] {cur_titulo}".strip(),
                        )
                        b_func = cb2.text_input(
                            "Funcionalidade do Bug",
                            value=cur_func or "Geral",
                        )
                        b_desc = st.text_area("Descrição do Defeito", value=default_desc)
                        cb3, cb4, cb5 = st.columns(3)
                        b_app = cb3.text_input("Aplicação", placeholder="Ex: Web, App...")
                        b_amb = cb4.selectbox("Ambiente", AMBIENTE_OPCOES)
                        b_prio = cb5.selectbox("Prioridade", PRIORIDADE_OPCOES, index=2)
                        if st.form_submit_button("Registrar Bug da Falha", use_container_width=True):
                            try:
                                create_bug(
                                    client=client,
                                    exec_id=exec_id,
                                    titulo=b_titulo,
                                    funcionalidade=b_func,
                                    descricao=b_desc,
                                    aplicacao=b_app,
                                    ambiente=b_amb,
                                    prioridade=b_prio,
                                )
                                st.session_state[flash_key] = (
                                    f"Bug registrado para o caso {selected_quick_id}!"
                                )
                                st.rerun()
                            except ValueError as exc:
                                st.warning(str(exc))
                            except RepositoryError as exc:
                                st.error(str(exc))

            st.divider()
            st.markdown(f"**📎 Anexar Evidência em {selected_quick_id}**")
            render_evidence_uploader(
                client=client,
                exec_id=exec_id,
                test_ids=test_ids,
                key_prefix="exec_ev",
                fixed_test_id=selected_quick_id,
                button_label="Anexar Evidência ao Caso",
            )
    elif not df_testes.empty:
        st.info("Nenhum caso de teste encontrado para os filtros selecionados.")

    editor_key = (
        f"ed_t_{exec_id}_{filter_mod}_{filter_status}_{clean_trimmed(filter_text)}"
        if is_filtered
        else f"ed_t_{exec_id}"
    )
    ed_t = st.data_editor(
        df_filtered,
        key=editor_key,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Status": st.column_config.SelectboxColumn("Status", options=STATUS_OPCOES),
        },
    )

    if st.button("Salvar Execução", use_container_width=True):
        try:
            df_to_save = (
                merge_filtered_test_edits(df_testes, ed_t, visible_ids=filtered_ids)
                if is_filtered
                else ed_t
            )
            orphaned_test_ids = save_tests(client, exec_id, df_to_save)
            _invalidate_cycle_pdf_cache(exec_id)
            st.success("Sincronizado!")
            if orphaned_test_ids:
                joined = ", ".join(orphaned_test_ids)
                st.warning(
                    f"Atenção: os seguintes IDs removidos ou renomeados ainda possuem "
                    f"evidências vinculadas no ciclo: {joined}."
                )
        except ValueError as exc:
            st.warning(str(exc))
        except RepositoryError as exc:
            st.error(str(exc))
