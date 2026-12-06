"""Construtores e exportação estática de gráficos Plotly para Dashboard e PDF."""

from __future__ import annotations

import importlib.metadata as importlib_metadata
import logging

import pandas as pd
import plotly
import plotly.express as px
from plotly.graph_objects import Figure

from app.config import CORES_GRAF

logger = logging.getLogger(__name__)


class ChartExportError(RuntimeError):
    """Erro na renderização estática dos gráficos para exportação em imagem."""


def _get_chart_engine_versions() -> tuple[str, str]:
    """Retorna as versões instaladas de plotly e kaleido para diagnóstico em log."""
    plotly_ver = getattr(plotly, "__version__", "unknown")
    try:
        kaleido_ver = importlib_metadata.version("kaleido")
    except importlib_metadata.PackageNotFoundError:
        kaleido_ver = "not-installed"
    except Exception:
        kaleido_ver = "unknown"
    return plotly_ver, kaleido_ver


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


def export_execution_charts_png(
    df_testes: pd.DataFrame,
    scale: int = 2,
) -> tuple[bytes | None, bytes | None]:
    """Exporta gráficos de execução para PNG em memória quando há casos de teste."""
    if df_testes.empty:
        return None, None

    fig_pie, fig_bar = build_execution_charts(df_testes)
    for fig in (fig_pie, fig_bar):
        fig.update_layout(paper_bgcolor="white", plot_bgcolor="white")

    try:
        pie_bytes = fig_pie.to_image(format="png", scale=scale)
        bar_bytes = fig_bar.to_image(format="png", scale=scale)
        return pie_bytes, bar_bytes
    except Exception as exc:
        plotly_ver, kaleido_ver = _get_chart_engine_versions()
        logger.exception(
            "Falha ao renderizar gráficos estáticos para PNG (plotly=%s, kaleido=%s).",
            plotly_ver,
            kaleido_ver,
        )
        raise ChartExportError(
            f"Falha ao renderizar gráficos estáticos (plotly={plotly_ver}, kaleido={kaleido_ver}): {exc}"
        ) from exc
