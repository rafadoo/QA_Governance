"""Construtores e exportação estática de gráficos Plotly para Dashboard e PDF."""

from __future__ import annotations

import importlib.metadata as importlib_metadata
import logging

import pandas as pd
import plotly
import plotly.express as px
from plotly.graph_objects import Figure

from app.config import CORES_BUG_INTEGRACAO, CORES_BUG_PRIO, CORES_GRAF
from app.services.qa_logic import clean_trimmed, wrap_label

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


def _build_unique_wrapped_labels(values: list[str], *, max_line_len: int = 20, max_lines: int = 2) -> dict[str, str]:
    """Mapeia nomes originais para rótulos quebrados evitando colisões visuais."""
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for original in values:
        wrapped = wrap_label(original, max_line_len=max_line_len, max_lines=max_lines)
        candidate = wrapped
        suffix = 2
        while candidate in used:
            candidate = f"{wrapped} ({suffix})"
            suffix += 1
        used.add(candidate)
        mapping[original] = candidate
    return mapping


def build_execution_charts(df_testes: pd.DataFrame) -> tuple[Figure, Figure]:
    """Constrói os gráficos agregados de Status Geral e Módulos com legibilidade para textos longos."""
    df_norm = df_testes.copy() if df_testes is not None else pd.DataFrame()
    if "Status" not in df_norm.columns:
        df_norm["Status"] = "Pendente"
    else:
        df_norm["Status"] = df_norm["Status"].apply(lambda v: clean_trimmed(v, "Pendente"))

    if "Funcionalidade" not in df_norm.columns:
        df_norm["Funcionalidade"] = "Sem Módulo"
    else:
        df_norm["Funcionalidade"] = df_norm["Funcionalidade"].apply(lambda v: clean_trimmed(v, "Sem Módulo"))

    pie_df = (
        df_norm.groupby("Status", dropna=False)
        .size()
        .reset_index(name="Quantidade")
    )
    fig_pie = px.pie(
        pie_df,
        names="Status",
        values="Quantidade",
        title="Status Geral",
        color="Status",
        color_discrete_map=CORES_GRAF,
        hole=0.5,
    )
    fig_pie.update_traces(
        textposition="inside",
        textinfo="percent+value",
        hovertemplate="<b>%{label}</b><br>Casos: %{value} (%{percent})<extra></extra>",
    )
    fig_pie.update_layout(
        margin=dict(l=20, r=20, t=55, b=45),
        legend=dict(orientation="h", yanchor="top", y=-0.05, xanchor="center", x=0.5),
    )

    bar_df = (
        df_norm.groupby(["Funcionalidade", "Status"], dropna=False)
        .size()
        .reset_index(name="Quantidade")
    )
    distinct_mods = bar_df["Funcionalidade"].tolist()
    unique_mods = list(dict.fromkeys(distinct_mods))
    label_map = _build_unique_wrapped_labels(unique_mods, max_line_len=20, max_lines=2)
    bar_df["Modulo_Label"] = bar_df["Funcionalidade"].map(label_map)

    use_horizontal = len(unique_mods) > 5 or any(len(mod) > 18 for mod in unique_mods)
    if use_horizontal:
        fig_bar = px.bar(
            bar_df,
            y="Modulo_Label",
            x="Quantidade",
            color="Status",
            orientation="h",
            title="Módulos",
            color_discrete_map=CORES_GRAF,
            custom_data=["Funcionalidade", "Status"],
            text="Quantidade",
        )
        fig_bar.update_layout(
            height=max(360, min(720, 150 + len(unique_mods) * 44)),
            margin=dict(l=20, r=20, t=75, b=40),
            xaxis=dict(title="Casos de Teste", automargin=True),
            yaxis=dict(title="", automargin=True, categoryorder="total ascending"),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=""),
        )
    else:
        fig_bar = px.bar(
            bar_df,
            x="Modulo_Label",
            y="Quantidade",
            color="Status",
            title="Módulos",
            color_discrete_map=CORES_GRAF,
            custom_data=["Funcionalidade", "Status"],
            text="Quantidade",
        )
        fig_bar.update_layout(
            margin=dict(l=20, r=20, t=75, b=50),
            xaxis=dict(title="", automargin=True),
            yaxis=dict(title="Casos de Teste", automargin=True),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=""),
        )

    fig_bar.update_traces(
        textposition="inside",
        hovertemplate="<b>%{customdata[0]}</b><br>Status: %{customdata[1]}<br>Quantidade: %{value}<extra></extra>",
    )
    return fig_pie, fig_bar


def build_bug_charts(df_bugs: pd.DataFrame) -> tuple[Figure, Figure]:
    """Constrói os gráficos agregados de indicadores de defeitos (Prioridade e Integração)."""
    df_norm = df_bugs.copy() if df_bugs is not None else pd.DataFrame()
    if "prioridade" not in df_norm.columns:
        df_norm["prioridade"] = "Não Informada"
    else:
        df_norm["prioridade"] = df_norm["prioridade"].apply(lambda v: clean_trimmed(v, "Não Informada"))

    if "status" not in df_norm.columns:
        df_norm["status"] = "Novo"
    else:
        df_norm["status"] = df_norm["status"].apply(lambda v: clean_trimmed(v, "Novo"))

    if "status_integracao" not in df_norm.columns:
        df_norm["status_integracao"] = "Nao Integrado"
    else:
        df_norm["status_integracao"] = df_norm["status_integracao"].apply(
            lambda v: clean_trimmed(v, "Nao Integrado")
        )

    prio_df = (
        df_norm.groupby("prioridade", dropna=False)
        .size()
        .reset_index(name="Quantidade")
    )
    fig_bugs_prio = px.pie(
        prio_df,
        names="prioridade",
        values="Quantidade",
        title="Bugs por Prioridade",
        color="prioridade",
        color_discrete_map=CORES_BUG_PRIO,
        hole=0.4,
    )
    fig_bugs_prio.update_traces(
        textposition="inside",
        textinfo="percent+value",
        hovertemplate="<b>%{label}</b><br>Bugs: %{value} (%{percent})<extra></extra>",
    )
    fig_bugs_prio.update_layout(
        margin=dict(l=20, r=20, t=55, b=45),
        legend=dict(orientation="h", yanchor="top", y=-0.05, xanchor="center", x=0.5),
    )

    status_df = (
        df_norm.groupby(["status", "status_integracao"], dropna=False)
        .size()
        .reset_index(name="Quantidade")
    )
    status_labels = _build_unique_wrapped_labels(
        list(dict.fromkeys(status_df["status"].tolist())),
        max_line_len=16,
        max_lines=2,
    )
    status_df["Status_Label"] = status_df["status"].map(status_labels)

    fig_bugs_status = px.bar(
        status_df,
        x="Status_Label",
        y="Quantidade",
        color="status_integracao",
        title="Status de Correção vs Integração",
        color_discrete_map=CORES_BUG_INTEGRACAO,
        custom_data=["status", "status_integracao"],
        text="Quantidade",
    )
    fig_bugs_status.update_traces(
        textposition="inside",
        hovertemplate="<b>%{customdata[0]}</b><br>Integração: %{customdata[1]}<br>Quantidade: %{value}<extra></extra>",
    )
    fig_bugs_status.update_layout(
        margin=dict(l=20, r=20, t=75, b=50),
        xaxis=dict(title="", automargin=True),
        yaxis=dict(title="Defeitos", automargin=True),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=""),
    )
    return fig_bugs_prio, fig_bugs_status


def export_execution_charts_png(
    df_testes: pd.DataFrame,
    scale: int = 2,
) -> tuple[bytes | None, bytes | None]:
    """Exporta gráficos de execução para PNG em memória com fundo branco e margens seguras."""
    if df_testes is None or df_testes.empty:
        return None, None

    fig_pie, fig_bar = build_execution_charts(df_testes)
    fig_pie.update_layout(paper_bgcolor="white", plot_bgcolor="white", width=760, height=440)
    bar_height = fig_bar.layout.height or 460
    fig_bar.update_layout(paper_bgcolor="white", plot_bgcolor="white", width=920, height=bar_height)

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
