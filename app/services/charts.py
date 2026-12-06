"""Construtores reutilizáveis de gráficos Plotly para Dashboard e Exportação PDF."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
from plotly.graph_objects import Figure

from app.config import CORES_GRAF


def build_execution_charts(df_testes: pd.DataFrame) -> tuple[Figure, Figure]:
    """Constrói os gráficos de pizza (Status) e barras (Módulos) de execução."""
    fig_pie = px.pie(
        df_testes,
        names="Status",
        title="Status Geral",
        color="Status",
        color_discrete_map=CORES_GRAF,
        hole=0.5,
    )
    fig_bar = px.bar(
        df_testes,
        x="Funcionalidade",
        color="Status",
        title="Módulos",
        color_discrete_map=CORES_GRAF,
    )
    return fig_pie, fig_bar


def build_bug_charts(df_bugs: pd.DataFrame) -> tuple[Figure, Figure]:
    """Constrói os gráficos de indicadores de defeitos (Prioridade e Integração)."""
    fig_bugs_prio = px.pie(
        df_bugs,
        names="prioridade",
        title="Bugs por Prioridade",
        hole=0.4,
    )
    fig_bugs_status = px.bar(
        df_bugs,
        x="status",
        color="status_integracao",
        title="Status de Correção vs Integração",
    )
    return fig_bugs_prio, fig_bugs_status
