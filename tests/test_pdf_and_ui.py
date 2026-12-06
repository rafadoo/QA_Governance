"""Testes para motor de PDF, gráficos, helpers de UI e fumaça Streamlit AppTest."""

from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
from PIL import Image
from streamlit.testing.v1 import AppTest

from app.services.charts import build_bug_charts, build_execution_charts
from app.services.pdf_report import gerar_pdf_completo
from app.ui.tabs.bugs import _build_functionality_options
from app.ui.tabs.export import _export_chart_images

_ENTRYPOINT = Path(__file__).resolve().parents[1] / "QaGovernance.py"


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), color=(75, 76, 106)).save(buf, format="PNG")
    return buf.getvalue()


def test_gerar_pdf_completo_empty_cycle_avoids_name_error() -> None:
    pdf_bytes = gerar_pdf_completo(
        ciclo_nome="Sprint Vazia — 2026",
        df_testes=pd.DataFrame(columns=["ID", "Funcionalidade", "Titulo", "Passos", "Esperado", "Status", "Observacao"]),
        df_crits=pd.DataFrame(),
        evs_data=[],
        img_pie_path=None,
        img_bar_path=None,
    )
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 500


def test_gerar_pdf_completo_unicode_and_evidence_http_handling(sample_testes_df, sample_criterios_df) -> None:
    png_bytes = _make_png_bytes()

    def fake_http_get(url: str, timeout: int = 10):
        resp = MagicMock()
        if "ok.png" in url:
            resp.content = png_bytes
            resp.headers = {"Content-Type": "image/png"}
            resp.raise_for_status.return_value = None
            return resp
        resp.raise_for_status.side_effect = RuntimeError("404 Not Found")
        return resp

    evs = [
        {"test_id": "CT-001", "caminho": "https://cdn.test/ok.png"},
        {"test_id": "CT-002", "caminho": "https://cdn.test/broken.png"},
    ]

    pdf_bytes = gerar_pdf_completo(
        ciclo_nome="Sprint 🚀 “Homologação” — Q4",
        df_testes=sample_testes_df,
        df_crits=sample_criterios_df,
        evs_data=evs,
        http_get=fake_http_get,
    )
    assert pdf_bytes.startswith(b"%PDF-")


def test_chart_builders_and_bug_functionality_options(sample_testes_df, sample_bugs_df) -> None:
    fig_pie, fig_bar = build_execution_charts(sample_testes_df)
    assert fig_pie.layout.title.text == "Status Geral"
    assert fig_bar.layout.title.text == "Módulos"

    fig_prio, fig_status = build_bug_charts(sample_bugs_df)
    assert fig_prio.layout.title.text == "Bugs por Prioridade"
    assert fig_status.layout.title.text == "Status de Correção vs Integração"

    df_with_nan = pd.DataFrame([{"Funcionalidade": float("nan")}, {"Funcionalidade": "Auth"}])
    assert _build_functionality_options(df_with_nan) == ["Auth", "Geral"]
    assert _build_functionality_options(pd.DataFrame()) == ["Geral"]


def test_streamlit_entrypoint_handles_missing_secrets_cleanly() -> None:
    at = AppTest.from_file(_ENTRYPOINT)
    at.secrets.clear()
    at.run()
    assert not at.exception
    assert len(at.error) == 1
    assert "SUPABASE_URL" in at.error[0].value


def test_streamlit_entrypoint_renders_login_when_secrets_present() -> None:
    at = AppTest.from_file(_ENTRYPOINT)
    at.secrets["SUPABASE_URL"] = "https://example.supabase.co"
    at.secrets["SUPABASE_KEY"] = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoiYW5vbiJ9.fake"
    at.run()
    assert not at.exception
    assert any("Login - QA Governance" in title.value for title in at.title)


def test_dashboard_tab_empty_tests_and_bugs_stay_inside_tab() -> None:
    def _run_tabs():
        import pandas as pd
        import streamlit as st
        from app.ui.tabs.dashboard import render_dashboard_tab

        tabs = st.tabs(["Dashboard", "Bugs"])
        with tabs[0]:
            render_dashboard_tab("Sprint 1", pd.DataFrame(), pd.DataFrame())
        with tabs[1]:
            st.write("Aba Bugs")

    at = AppTest.from_function(_run_tabs)
    at.run()
    assert not at.exception
    assert len(at.info) == 1
    assert "Nenhum caso de teste" in at.info[0].value


def test_export_tab_empty_tests_and_pdf_cache_invalidation(make_fake_supabase) -> None:
    assert _export_chart_images(pd.DataFrame()) == (None, None)

    def _run_export():
        from unittest.mock import MagicMock
        import pandas as pd
        import streamlit as st
        from app.ui.tabs.export import render_export_tab

        resp = MagicMock()
        resp.data = []
        client = MagicMock()
        client.table.return_value.select.return_value.eq.return_value.order.return_value.execute.return_value = resp

        st.session_state["pdf_final"] = {"exec_id": 99, "bytes": b"%PDF-old"}
        render_export_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_testes=pd.DataFrame(), df_crits=pd.DataFrame())

    at = AppTest.from_function(_run_export)
    at.run()
    assert not at.exception
    # Não deve exibir botão de download para PDF pertencente a outro ciclo (exec_id=99)
    assert len(at.button) == 1  # apenas "Gerar Relatório PDF"
    at.button[0].click().run()
    assert not at.exception
    assert any("PDF gerado!" in msg.value for msg in at.success)
    assert at.session_state["pdf_final"]["exec_id"] == 1


