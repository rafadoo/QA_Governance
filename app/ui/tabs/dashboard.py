"""Aba Dashboard com visão executiva do estado atual, indicadores de execução e defeitos."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

import pandas as pd
import streamlit as st

from app.config import BUG_CRITICAL_PRIORITIES, BUG_OPEN_STATUSES
from app.services.charts import build_bug_charts, build_execution_charts
from app.services.qa_logic import (
    build_module_health_df,
    clean_text,
    clean_trimmed,
    compute_cycle_health_summary,
)

_READINESS_ICON = {
    "success": "🟢",
    "warning": "🟡",
    "error": "🔴",
    "info": "⚪",
}


def render_dashboard_tab(
    ciclo_ativo: str,
    df_testes: pd.DataFrame,
    df_bugs: pd.DataFrame,
    *,
    df_crits: pd.DataFrame | None = None,
    links: Sequence[Mapping[str, Any]] | None = None,
    evidences: Sequence[Mapping[str, Any]] | None = None,
    cycle_meta: Mapping[str, Any] | None = None,
    cycles_df: pd.DataFrame | None = None,
) -> None:
    """Renderiza painel executivo de estado atual, gráficos e visão de módulos/projetos."""
    tests_df = df_testes if df_testes is not None else pd.DataFrame()
    bugs_df = df_bugs if df_bugs is not None else pd.DataFrame()
    crits_df = df_crits if df_crits is not None else pd.DataFrame()
    links_list = list(links or [])
    ev_count = len(list(evidences or []))

    summary = compute_cycle_health_summary(tests_df, crits_df, links_list, bugs_df)
    meta = dict(cycle_meta or {})
    projeto = clean_trimmed(meta.get("projeto"), "")
    status_ciclo = clean_trimmed(meta.get("status_ciclo"), "Em Andamento")
    data_ciclo = clean_trimmed(meta.get("data"), "")
    desc_ciclo = clean_text(meta.get("descricao"), "").strip()

    with st.container(border=True):
        badge_icon = _READINESS_ICON.get(summary["readiness_level"], "⚪")
        st.markdown(f"#### {ciclo_ativo}")
        context_items = [
            f"**Prontidão QA:** {badge_icon} {summary['readiness_label']}",
            f"**Status do Ciclo:** `{status_ciclo}`",
        ]
        if projeto:
            context_items.insert(0, f"**Projeto:** {projeto}")
        if data_ciclo:
            context_items.append(f"**Data:** {data_ciclo}")
        if ev_count:
            context_items.append(f"**Evidências:** {ev_count}")
        st.markdown(" | ".join(context_items))
        if desc_ciclo:
            st.caption(desc_ciclo)

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Casos de Teste", summary["total_tests"])
    k2.metric(
        "Executado",
        f"{summary['execution_rate']:.0f}%",
        delta=f"{summary['executed_tests']}/{summary['applicable_tests']} aplicáveis",
        delta_color="off",
    )
    k3.metric(
        "Aprovação (OK)",
        f"{summary['pass_rate']:.0f}%",
        delta=f"{summary['ok_tests']} OK",
        delta_color="off",
    )
    k4.metric(
        "Falha / Bloq.",
        summary["failed_blocked_tests"],
        delta=f"{summary['failed_tests']} falha | {summary['blocked_tests']} bloq.",
        delta_color="off",
    )
    k5.metric(
        "Cobertura Critérios",
        f"{summary['coverage_rate']:.0f}%" if summary["total_crits"] else "-",
        delta=f"{summary['covered_crits']}/{summary['total_crits']} vinculados",
        delta_color="off",
    )
    k6.metric(
        "Bugs Abertos",
        summary["open_bugs"],
        delta=f"{summary['critical_open_bugs']} críticos/altos",
        delta_color="off",
    )

    if not tests_df.empty:
        c1, c2 = st.columns(2)
        fig_pie, fig_bar = build_execution_charts(tests_df)
        c1.plotly_chart(fig_pie, use_container_width=True)
        c2.plotly_chart(fig_bar, use_container_width=True)
    else:
        st.info("Nenhum caso de teste cadastrado neste ciclo. Cadastre casos na aba 'Execução'.")

    if not bugs_df.empty:
        st.divider()
        st.subheader("Indicadores de Defeitos")
        c1, c2 = st.columns(2)
        fig_bugs_prio, fig_bugs_status = build_bug_charts(bugs_df)
        c1.plotly_chart(fig_bugs_prio, use_container_width=True)
        c2.plotly_chart(fig_bugs_status, use_container_width=True)

    module_health_df = build_module_health_df(tests_df, crits_df, links_list, bugs_df)
    if not module_health_df.empty:
        st.divider()
        st.subheader("Estado Atual por Módulo")
        st.dataframe(
            module_health_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Modulo": st.column_config.TextColumn("Módulo / Funcionalidade", width="large"),
                "Total_Casos": st.column_config.NumberColumn("Casos"),
                "Executados": st.column_config.NumberColumn("Exec."),
                "OK": st.column_config.NumberColumn("OK"),
                "Falha_Bloq": st.column_config.NumberColumn("Falha/Bloq."),
                "Pendentes": st.column_config.NumberColumn("Pend."),
                "Taxa_Aprovacao_Pct": st.column_config.NumberColumn("Aprovação (%)", format="%.1f%%"),
                "Criterios": st.column_config.NumberColumn("Critérios"),
                "Criterios_Cobertos": st.column_config.NumberColumn("Crit. Cobertos"),
                "Bugs_Abertos": st.column_config.NumberColumn("Bugs Abertos"),
                "Total_Bugs": st.column_config.NumberColumn("Total Bugs"),
                "Situacao": st.column_config.TextColumn("Situação"),
            },
        )

    # Bloqueios e pendências imediatas para leitura rápida do estado atual
    failed_rows = (
        tests_df[tests_df["Status"].isin(["Falha", "Bloqueado"])]
        if not tests_df.empty and "Status" in tests_df.columns
        else pd.DataFrame()
    )
    open_critical_bugs = (
        bugs_df[
            bugs_df["status"].isin(BUG_OPEN_STATUSES)
            & bugs_df["prioridade"].isin(BUG_CRITICAL_PRIORITIES)
        ]
        if not bugs_df.empty and {"status", "prioridade"}.issubset(bugs_df.columns)
        else pd.DataFrame()
    )
    if not failed_rows.empty or not open_critical_bugs.empty or summary["uncovered_crits"] > 0:
        st.divider()
        st.subheader("Pontos de Atenção e Bloqueios")
        b1, b2 = st.columns(2)
        with b1:
            st.markdown("**Casos com Falha ou Bloqueio**")
            if failed_rows.empty:
                st.caption("Nenhum caso com status Falha ou Bloqueado.")
            else:
                for _, trow in failed_rows.head(8).iterrows():
                    tid = clean_trimmed(trow.get("ID"), "-")
                    ttitle = clean_trimmed(trow.get("Titulo"), "Sem título")
                    tmod = clean_trimmed(trow.get("Funcionalidade"), "Sem Módulo")
                    tstat = clean_trimmed(trow.get("Status"), "-")
                    st.markdown(f"- **{tid}** (`{tstat}`) — **{tmod}**: {ttitle}")
                if len(failed_rows) > 8:
                    st.caption(f"... e mais {len(failed_rows) - 8} caso(s) com falha/bloqueio.")
        with b2:
            st.markdown("**Bugs Críticos/Altos Abertos & Cobertura**")
            if open_critical_bugs.empty:
                st.caption("Nenhum bug aberto com prioridade Alta ou Crítica.")
            else:
                for _, brow in open_critical_bugs.head(8).iterrows():
                    btit = clean_trimmed(brow.get("titulo"), "Sem título")
                    bmod = clean_trimmed(brow.get("funcionalidade"), "Geral")
                    bprio = clean_trimmed(brow.get("prioridade"), "-")
                    bstat = clean_trimmed(brow.get("status"), "Novo")
                    st.markdown(f"- **[{bprio}]** ({bstat}) — **{bmod}**: {btit}")
            if summary["uncovered_crits"] > 0:
                st.caption(
                    f"Atenção: {summary['uncovered_crits']} critério(s) de aceite ainda sem caso de teste vinculado."
                )

    if cycles_df is not None and not cycles_df.empty:
        with st.expander("📋 Visão Geral de Projetos e Ciclos", expanded=False):
            cols_to_show = [
                c
                for c in ("id", "projeto", "titulo", "status_ciclo", "data")
                if c in cycles_df.columns
            ]
            if cols_to_show:
                st.dataframe(
                    cycles_df[cols_to_show],
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "id": st.column_config.NumberColumn("ID"),
                        "projeto": st.column_config.TextColumn("Projeto", width="medium"),
                        "titulo": st.column_config.TextColumn("Título do Ciclo", width="large"),
                        "status_ciclo": st.column_config.TextColumn("Status"),
                        "data": st.column_config.TextColumn("Data"),
                    },
                )
