"""Aba de Execução de Casos de Teste."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from supabase import Client

from app.config import AMBIENTE_OPCOES, PRIORIDADE_OPCOES, STATUS_OPCOES, TEST_TEMPLATES
from app.repositories.bugs_repo import create_bug
from app.repositories.links_repo import sync_links_for_test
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
from app.ui.components.evidence_uploader import invalidate_cycle_pdf_cache, render_evidence_uploader
from app.ui.components.state_sync import sync_widget_state


def _navigate_to_evidences_tab(exec_id: int, test_id: str) -> None:
    """Define o contexto do caso em foco e ativa a aba Evidências antes da renderização."""
    st.session_state["evidence_view_context"] = {
        "exec_id": exec_id,
        "test_id": test_id,
    }
    st.session_state["main_tabs"] = "Evidências"


def render_execution_tab(
    client: Client,
    exec_id: int,
    ciclo_ativo: str,
    df_testes: pd.DataFrame,
    available_cycles: list[tuple[int, str]] | None = None,
    df_crits: pd.DataFrame | None = None,
    links: list[dict] | None = None,
    evidences: list[dict] | None = None,
) -> None:
    """Renderiza criação rápida, clonagem, edição tabular e salvamento seguro dos casos de teste."""
    st.subheader(f"Casos de Teste - {ciclo_ativo}")

    flash_key = f"flash_test_{exec_id}"
    flash_warn_key = f"flash_test_warn_{exec_id}"
    if flash_msg := st.session_state.pop(flash_key, None):
        st.success(flash_msg)
    if flash_warn := st.session_state.pop(flash_warn_key, None):
        st.warning(flash_warn)

    col_fast, col_empty = st.columns([3, 1])
    with col_empty:
        if st.button("➕ Novo Caso de Teste", use_container_width=True):
            try:
                new_id = create_empty_test(client, exec_id)
                invalidate_cycle_pdf_cache(exec_id)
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
                        invalidate_cycle_pdf_cache(exec_id)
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
                        invalidate_cycle_pdf_cache(dest_cycle[0])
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

    links_list = links if links is not None else []
    crits_df = df_crits if df_crits is not None else pd.DataFrame()
    evs_list = evidences if evidences is not None else []
    linked_test_ids = {
        clean_trimmed(item.get("test_id"))
        for item in links_list
        if clean_trimmed(item.get("test_id"))
    }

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
    only_unlinked = st.checkbox(
        "Somente sem critério vinculado",
        key=f"exec_filter_unlinked_{exec_id}",
    )

    df_filtered = filter_tests_df(
        df_testes,
        modulo=filter_mod,
        status=filter_status,
        search_text=filter_text,
        only_unlinked=only_unlinked,
        linked_test_ids=linked_test_ids,
    )
    is_filtered = (
        filter_mod != "Todos"
        or filter_status != "Todos"
        or bool(clean_trimmed(filter_text))
        or only_unlinked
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

            with st.container(border=True):
                if cur_titulo:
                    st.markdown(f"**Título:** {cur_titulo}")
                st.markdown(f"**Módulo:** {cur_func or 'Geral'}")
                st.markdown("**Passos:**")
                st.markdown(cur_passos.replace("\n", "  \n") if cur_passos else "_Não informado_")
                st.markdown("**Resultado Esperado:**")
                st.markdown(cur_esperado.replace("\n", "  \n") if cur_esperado else "_Não informado_")

            normalized_quick_status = cur_status if cur_status in STATUS_OPCOES else STATUS_OPCOES[0]
            quick_status_key = f"quick_status_{exec_id}_{selected_quick_id}"
            quick_obs_key = f"quick_obs_{exec_id}_{selected_quick_id}"
            sync_widget_state(quick_status_key, normalized_quick_status, normalized_quick_status)
            sync_widget_state(quick_obs_key, cur_obs, cur_obs)

            c_qs, c_qo = st.columns([1, 2])
            quick_status = c_qs.selectbox(
                "Status do Caso",
                options=STATUS_OPCOES,
                key=quick_status_key,
            )
            quick_obs = c_qo.text_area(
                "Observação da Execução",
                key=quick_obs_key,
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
                    invalidate_cycle_pdf_cache(exec_id)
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
            st.markdown(f"**🔗 Critérios de Aceite Vinculados a {selected_quick_id}**")
            crit_options = (
                [clean_trimmed(cid) for cid in crits_df["ID"].tolist() if clean_trimmed(cid)]
                if not crits_df.empty and "ID" in crits_df.columns
                else []
            )
            current_linked_crits = [
                clean_trimmed(item.get("crit_id"))
                for item in links_list
                if clean_trimmed(item.get("test_id")) == selected_quick_id
                and clean_trimmed(item.get("crit_id"))
            ]
            all_crit_options = list(dict.fromkeys([*crit_options, *current_linked_crits]))
            if not all_crit_options:
                st.caption("Cadastre critérios na aba 'Critérios' para vincular a este caso.")
            else:
                crit_info_map = (
                    {
                        clean_trimmed(crow.get("ID")): (
                            f"{clean_trimmed(crow.get('ID'))}"
                            + (
                                f" ({clean_trimmed(crow.get('Funcionalidade'))})"
                                if clean_trimmed(crow.get("Funcionalidade"))
                                else ""
                            )
                            + (
                                f" — {clean_trimmed(crow.get('Descricao'))}"
                                if clean_trimmed(crow.get("Descricao"))
                                else ""
                            )
                        )
                        for _, crow in crits_df.iterrows()
                        if clean_trimmed(crow.get("ID"))
                    }
                    if not crits_df.empty and "ID" in crits_df.columns
                    else {}
                )
                quick_crits_key = f"quick_crits_{exec_id}_{selected_quick_id}"
                sync_widget_state(
                    quick_crits_key,
                    list(current_linked_crits),
                    tuple(sorted(current_linked_crits)),
                )
                selected_crits = st.multiselect(
                    "Critérios de Aceite Vinculados",
                    options=all_crit_options,
                    format_func=lambda cid: crit_info_map.get(cid, cid),
                    key=quick_crits_key,
                )
                if selected_crits:
                    for cid in selected_crits:
                        st.caption(f"• {crit_info_map.get(cid, cid)}")
                if st.button(
                    "Salvar Vínculos de Critérios",
                    key=f"quick_save_links_{exec_id}_{selected_quick_id}",
                    use_container_width=True,
                ):
                    try:
                        diff_counts = sync_links_for_test(
                            client=client,
                            exec_id=exec_id,
                            test_id=selected_quick_id,
                            crit_ids=selected_crits,
                        )
                        invalidate_cycle_pdf_cache(exec_id)
                        st.session_state[flash_key] = (
                            f"Vínculos do caso {selected_quick_id} atualizados "
                            f"(+{diff_counts['added']} / -{diff_counts['removed']})."
                        )
                        st.rerun()
                    except ValueError as exc:
                        st.warning(str(exc))
                    except RepositoryError as exc:
                        st.error(str(exc))

            st.divider()
            case_evidences = [
                ev for ev in evs_list if clean_trimmed(ev.get("test_id")) == selected_quick_id
            ]
            c_ev_info, c_ev_nav = st.columns([2, 1])
            c_ev_info.markdown(f"**📎 Evidências Vinculadas ({len(case_evidences)})**")
            if case_evidences:
                for idx, ev in enumerate(case_evidences, start=1):
                    ev_path = clean_text(ev.get("caminho"), "")
                    ev_name = ev_path.rstrip("/").split("/")[-1].split("?")[0] or f"evidencia_{idx}"
                    ev_date = clean_trimmed(ev.get("data"), "")
                    suffix_date = f" ({ev_date})" if ev_date else ""
                    c_ev_info.caption(f"{idx}. {ev_name}{suffix_date}")
            else:
                c_ev_info.caption("Nenhuma evidência vinculada a este caso ainda.")

            c_ev_nav.button(
                "🔍 Abrir na Aba Evidências",
                key=f"quick_open_ev_{exec_id}_{selected_quick_id}",
                on_click=_navigate_to_evidences_tab,
                args=(exec_id, selected_quick_id),
                use_container_width=True,
            )

            st.markdown(f"**📎 Anexar Evidência em {selected_quick_id}**")
            render_evidence_uploader(
                client=client,
                exec_id=exec_id,
                test_ids=test_ids,
                key_prefix="exec_ev",
                fixed_test_id=selected_quick_id,
                button_label="Anexar Evidência ao Caso",
                flash_key=flash_key,
            )
    elif not df_testes.empty:
        st.info("Nenhum caso de teste encontrado para os filtros selecionados.")

    editor_key = (
        f"ed_t_{exec_id}_{filter_mod}_{filter_status}_{clean_trimmed(filter_text)}_{only_unlinked}"
        if is_filtered
        else f"ed_t_{exec_id}"
    )
    ed_t = st.data_editor(
        df_filtered,
        key=editor_key,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "ID": st.column_config.TextColumn("ID", width="small"),
            "Funcionalidade": st.column_config.TextColumn("Funcionalidade", width="medium"),
            "Titulo": st.column_config.TextColumn("Título", width="large"),
            "Passos": st.column_config.TextColumn("Passos", width="large"),
            "Esperado": st.column_config.TextColumn("Resultado Esperado", width="large"),
            "Status": st.column_config.SelectboxColumn("Status", options=STATUS_OPCOES, width="small"),
            "Observacao": st.column_config.TextColumn("Observação", width="medium"),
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
            invalidate_cycle_pdf_cache(exec_id)
            st.session_state[flash_key] = "Sincronizado!"
            if orphaned_test_ids:
                joined = ", ".join(orphaned_test_ids)
                st.session_state[flash_warn_key] = (
                    f"Atenção: os seguintes IDs removidos ou renomeados ainda possuem "
                    f"evidências vinculadas no ciclo: {joined}."
                )
            st.rerun()
        except ValueError as exc:
            st.warning(str(exc))
        except RepositoryError as exc:
            st.error(str(exc))
