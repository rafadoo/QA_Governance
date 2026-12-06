"""Aba Dashboard com indicadores de execução de testes e defeitos."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.services.charts import build_bug_charts, build_execution_charts


def render_dashboard_tab(
    ciclo_ativo: str,
    df_testes: pd.DataFrame,
    df_bugs: pd.DataFrame,
) -> None:
    """Renderiza gráficos de execução e defeitos estritamente dentro da aba Dashboard."""
    st.subheader(f"QA Governance - {ciclo_ativo}")
    if not df_testes.empty:
        c1, c2 = st.columns(2)
        fig_pie, fig_bar = build_execution_charts(df_testes)
        c1.plotly_chart(fig_pie, use_container_width=True)
        c2.plotly_chart(fig_bar, use_container_width=True)
    else:
        st.info("Nenhum caso de teste cadastrado neste ciclo. Cadastre casos na aba 'Execução'.")

    if not df_bugs.empty:
        st.divider()
        st.subheader("Indicadores de Defeitos")
        c1, c2 = st.columns(2)
        fig_bugs_prio, fig_bugs_status = build_bug_charts(df_bugs)
        c1.plotly_chart(fig_bugs_prio, use_container_width=True)
        c2.plotly_chart(fig_bugs_status, use_container_width=True)
