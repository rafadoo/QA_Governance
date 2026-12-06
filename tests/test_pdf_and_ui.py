"""Testes para motor de PDF, gráficos, helpers de UI e fumaça Streamlit AppTest."""

from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
from PIL import Image
import pytest
from streamlit.testing.v1 import AppTest

from app.services.charts import (
    ChartExportError,
    build_bug_charts,
    build_execution_charts,
    export_execution_charts_png,
)
from app.services.pdf_report import gerar_pdf_completo
from app.ui.tabs.bugs import _build_functionality_options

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


def test_export_execution_charts_png_and_pdf_integration(sample_testes_df, sample_criterios_df) -> None:
    pie_png, bar_png = export_execution_charts_png(sample_testes_df)
    assert isinstance(pie_png, bytes) and pie_png.startswith(b"\x89PNG\r\n\x1a\n")
    assert isinstance(bar_png, bytes) and bar_png.startswith(b"\x89PNG\r\n\x1a\n")

    pdf_bytes = gerar_pdf_completo(
        ciclo_nome="Sprint Real com Gráficos",
        df_testes=sample_testes_df,
        df_crits=sample_criterios_df,
        evs_data=[],
        img_pie_path=pie_png,
        img_bar_path=bar_png,
    )
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 5000


def test_export_execution_charts_png_raises_chart_export_error_with_versions(monkeypatch, sample_testes_df) -> None:
    def _boom(*args, **kwargs):
        raise RuntimeError("Kaleido failure")

    monkeypatch.setattr("plotly.graph_objects.Figure.to_image", _boom)

    with pytest.raises(ChartExportError) as exc_info:
        export_execution_charts_png(sample_testes_df)

    msg = str(exc_info.value)
    assert "plotly=" in msg
    assert "kaleido=" in msg


def test_export_tab_empty_tests_and_pdf_cache_invalidation(make_fake_supabase) -> None:
    assert export_execution_charts_png(pd.DataFrame()) == (None, None)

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


def test_export_tab_non_empty_tests_and_graceful_degradation(monkeypatch, sample_testes_df, sample_criterios_df) -> None:
    def _run_export_with_data():
        from unittest.mock import MagicMock
        import pandas as pd
        from app.ui.tabs.export import render_export_tab

        resp = MagicMock()
        resp.data = []
        client = MagicMock()
        client.table.return_value.select.return_value.eq.return_value.order.return_value.execute.return_value = resp

        df_t = pd.DataFrame(
            [
                {
                    "ID": "CT-001",
                    "Funcionalidade": "Login",
                    "Titulo": "Autenticação com sucesso",
                    "Passos": "1. Informar e-mail",
                    "Esperado": "Acessar painel",
                    "Status": "OK",
                    "Observacao": "",
                }
            ]
        )
        render_export_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_testes=df_t, df_crits=pd.DataFrame())

    # 1) Caminho feliz real com Kaleido + Plotly < 6
    at_ok = AppTest.from_function(_run_export_with_data)
    at_ok.run()
    assert not at_ok.exception
    gerar_btn = next(btn for btn in at_ok.button if "Gerar Relatório PDF" in btn.label)
    gerar_btn.click().run()
    assert not at_ok.exception
    assert not at_ok.warning
    assert any("PDF gerado!" in msg.value for msg in at_ok.success)
    assert at_ok.session_state["pdf_final"]["bytes"].startswith(b"%PDF-")

    # 2) Degradação graciosa quando o motor de gráficos falha
    def _fail_charts(*args, **kwargs):
        raise ChartExportError("Kaleido indisponível")

    monkeypatch.setattr("app.ui.tabs.export.export_execution_charts_png", _fail_charts)
    at_deg = AppTest.from_function(_run_export_with_data)
    at_deg.run()
    gerar_btn_deg = next(btn for btn in at_deg.button if "Gerar Relatório PDF" in btn.label)
    gerar_btn_deg.click().run()
    assert not at_deg.exception
    assert any("sem os gráficos" in msg.value for msg in at_deg.warning)
    assert any("PDF gerado!" in msg.value for msg in at_deg.success)
    assert at_deg.session_state["pdf_final"]["bytes"].startswith(b"%PDF-")

    # Garante também que gerar_pdf_completo suporta modo charts_unavailable=True diretamente
    pdf_degraded = gerar_pdf_completo(
        ciclo_nome="Sprint Degradada",
        df_testes=sample_testes_df,
        df_crits=sample_criterios_df,
        evs_data=[],
        charts_unavailable=True,
    )
    assert pdf_degraded.startswith(b"%PDF-")


