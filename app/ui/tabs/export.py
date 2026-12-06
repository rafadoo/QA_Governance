"""Aba de upload de evidências em nuvem e exportação de relatório PDF."""

from __future__ import annotations

import logging
import os
import tempfile

import pandas as pd
import streamlit as st
from supabase import Client

from app.config import EVIDENCE_ALLOWED_TYPES
from app.repositories.evidence_repo import fetch_evidences, upload_and_link_evidence
from app.services.charts import build_execution_charts
from app.services.pdf_report import gerar_pdf_completo
from app.services.qa_logic import clean_trimmed
from app.supabase_client import RepositoryError

logger = logging.getLogger(__name__)


def _export_chart_images(df_testes: pd.DataFrame) -> tuple[str | None, str | None]:
    """Exporta gráficos de execução para arquivos PNG temporários quando há casos de teste."""
    if df_testes.empty:
        return None, None

    fig_pie, fig_bar = build_execution_charts(df_testes)
    for fig in (fig_pie, fig_bar):
        fig.update_layout(paper_bgcolor="white", plot_bgcolor="white")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as t1:
        pie_path = t1.name
    with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as t2:
        bar_path = t2.name

    try:
        fig_pie.write_image(pie_path, engine="kaleido", scale=2)
        fig_bar.write_image(bar_path, engine="kaleido", scale=2)
        return pie_path, bar_path
    except Exception:
        for path in (pie_path, bar_path):
            if os.path.exists(path):
                os.unlink(path)
        raise


def render_export_tab(
    client: Client,
    exec_id: int,
    ciclo_ativo: str,
    df_testes: pd.DataFrame,
    df_crits: pd.DataFrame,
) -> None:
    """Renderiza upload seguro de evidências e geração/download do relatório PDF."""
    st.subheader("Anexos na Nuvem")

    test_ids = (
        [clean_trimmed(tid) for tid in df_testes["ID"].tolist() if clean_trimmed(tid)]
        if not df_testes.empty
        else []
    )
    if not test_ids:
        st.info("Cadastre ao menos um caso de teste na aba 'Execução' para vincular evidências.")
    else:
        target = st.selectbox("ID do Teste", test_ids)
        img = st.file_uploader("Upload de Evidência", type=list(EVIDENCE_ALLOWED_TYPES))
        if st.button("Vincular ao Caso de Teste"):
            if img is None:
                st.warning("Selecione uma imagem antes de vincular.")
            else:
                try:
                    upload_and_link_evidence(
                        client=client,
                        exec_id=exec_id,
                        test_id=target,
                        filename=img.name,
                        content=img.getvalue(),
                        content_type=getattr(img, "type", None),
                    )
                    st.success("Evidência salva no Storage!")
                except ValueError as exc:
                    st.warning(str(exc))
                except RepositoryError as exc:
                    st.error(str(exc))

    if st.button("Gerar Relatório PDF", use_container_width=True):
        pie_path: str | None = None
        bar_path: str | None = None
        try:
            pie_path, bar_path = _export_chart_images(df_testes)
            evs_data = fetch_evidences(client, exec_id)
            pdf_data = gerar_pdf_completo(
                ciclo_nome=ciclo_ativo,
                df_testes=df_testes,
                df_crits=df_crits,
                evs_data=evs_data,
                img_pie_path=pie_path,
                img_bar_path=bar_path,
            )
            st.session_state["pdf_final"] = {"exec_id": exec_id, "bytes": pdf_data}
            st.success("PDF gerado!")
        except RepositoryError as exc:
            st.error(str(exc))
        except Exception:
            logger.exception("Erro ao gerar relatório PDF para o ciclo %s.", exec_id)
            st.error("Não foi possível gerar o relatório PDF. Verifique os dados e tente novamente.")
        finally:
            for path in (pie_path, bar_path):
                if path and os.path.exists(path):
                    os.unlink(path)

    cached_pdf = st.session_state.get("pdf_final")
    if isinstance(cached_pdf, dict) and cached_pdf.get("exec_id") == exec_id:
        st.download_button(
            "Baixar PDF",
            cached_pdf["bytes"],
            f"QA_{ciclo_ativo}.pdf",
            use_container_width=True,
        )
