"""Aba de upload de evidências em nuvem e exportação de relatório PDF."""

from __future__ import annotations

import logging
from typing import Any, Mapping, Sequence

import pandas as pd
import streamlit as st
from supabase import Client

from app.repositories.evidence_repo import fetch_evidences
from app.services.charts import ChartExportError, export_execution_charts_png
from app.services.pdf_report import gerar_pdf_completo
from app.services.qa_logic import build_cycle_pdf_filename, clean_trimmed
from app.supabase_client import RepositoryError
from app.ui.components.evidence_uploader import render_evidence_uploader

logger = logging.getLogger(__name__)


def render_export_tab(
    client: Client,
    exec_id: int,
    ciclo_ativo: str,
    df_testes: pd.DataFrame,
    df_crits: pd.DataFrame,
    *,
    df_bugs: pd.DataFrame | None = None,
    links: Sequence[Mapping[str, Any]] | None = None,
    cycle_meta: Mapping[str, Any] | None = None,
) -> None:
    """Renderiza upload seguro de evidências e geração/download do relatório PDF."""
    st.subheader("Anexos na Nuvem")

    test_ids = (
        [clean_trimmed(tid) for tid in df_testes["ID"].tolist() if clean_trimmed(tid)]
        if not df_testes.empty
        else []
    )
    render_evidence_uploader(
        client=client,
        exec_id=exec_id,
        test_ids=test_ids,
        key_prefix="export_ev",
    )

    if st.button("Gerar Relatório PDF", use_container_width=True):
        pie_img: bytes | None = None
        bar_img: bytes | None = None
        charts_unavailable = False

        try:
            pie_img, bar_img = export_execution_charts_png(df_testes)
        except ChartExportError:
            charts_unavailable = True
            logger.warning(
                "Exportação dos gráficos falhou para o ciclo %s; gerando PDF em modo degradado.",
                exec_id,
                exc_info=True,
            )
            st.warning(
                "Não foi possível renderizar as imagens dos gráficos neste ambiente. "
                "O relatório PDF será gerado sem os gráficos."
            )

        try:
            evs_data = fetch_evidences(client, exec_id)
            pdf_data = gerar_pdf_completo(
                ciclo_nome=ciclo_ativo,
                df_testes=df_testes,
                df_crits=df_crits,
                evs_data=evs_data,
                img_pie_path=pie_img,
                img_bar_path=bar_img,
                charts_unavailable=charts_unavailable,
                df_bugs=df_bugs,
                links=links,
                cycle_meta=cycle_meta,
            )
            st.session_state["pdf_final"] = {"exec_id": exec_id, "bytes": pdf_data}
            st.success("PDF gerado!")
        except RepositoryError as exc:
            st.error(str(exc))
        except Exception:
            logger.exception("Erro ao gerar relatório PDF para o ciclo %s.", exec_id)
            st.error("Não foi possível gerar o relatório PDF. Verifique os dados e tente novamente.")

    cached_pdf = st.session_state.get("pdf_final")
    if isinstance(cached_pdf, dict) and cached_pdf.get("exec_id") == exec_id:
        download_name = build_cycle_pdf_filename(ciclo_ativo)
        st.download_button(
            "Baixar PDF",
            cached_pdf["bytes"],
            download_name,
            mime="application/pdf",
            use_container_width=True,
        )
