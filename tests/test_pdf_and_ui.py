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


def test_quick_creation_ui_for_criteria_and_execution(sample_criterios_df, sample_testes_df) -> None:
    def _run_criteria():
        from unittest.mock import MagicMock
        import pandas as pd
        from app.ui.tabs.criteria import render_criteria_tab

        resp = MagicMock()
        resp.data = [{"crit_id": "CA-001"}]
        client = MagicMock()
        client.table.return_value.select.return_value.eq.return_value.execute.return_value = resp
        client.table.return_value.insert.return_value.execute.return_value = MagicMock(data=[])

        df_c = pd.DataFrame(
            [{"ID": "CA-001", "Funcionalidade": "Auth", "Descricao": "Desc", "Tipo": "Funcional", "Prioridade": "Alta", "Responsavel": "QA", "Status": "OK"}]
        )
        render_criteria_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_crits=df_c)

    at_c = AppTest.from_function(_run_criteria)
    at_c.run()
    assert not at_c.exception
    at_c.text_area[0].set_value("Validar sessão expirada")
    submit_c = next(btn for btn in at_c.button if "Criar Critério Rápido" in btn.label)
    submit_c.click().run()
    assert not at_c.exception
    assert any("CA-002" in msg.value for msg in at_c.success)

    def _run_execution():
        from unittest.mock import MagicMock
        import pandas as pd
        from app.ui.tabs.execution import render_execution_tab

        resp = MagicMock()
        resp.data = [{"test_id": "CT-001"}]
        client = MagicMock()
        client.table.return_value.select.return_value.eq.return_value.execute.return_value = resp
        client.table.return_value.insert.return_value.execute.return_value = MagicMock(data=[])

        df_t = pd.DataFrame(
            [{"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "Login", "Passos": "1", "Esperado": "OK", "Status": "OK", "Observacao": ""}]
        )
        render_execution_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_testes=df_t)

    at_t = AppTest.from_function(_run_execution)
    at_t.run()
    assert not at_t.exception
    titulo_input = next(ti for ti in at_t.text_input if "Título do Caso" in ti.label)
    titulo_input.set_value("Validar logout")
    submit_t = next(btn for btn in at_t.button if "Criar Caso Rápido" in btn.label)
    submit_t.click().run()
    assert not at_t.exception
    assert any("CT-002" in msg.value for msg in at_t.success)


def test_sidebar_clone_cycle_and_execution_clone_tests_ui() -> None:
    def _run_sidebar():
        from unittest.mock import MagicMock
        from app.ui.sidebar import render_sidebar

        exec_list_resp = MagicMock(data=[{"id": 1, "titulo": "Sprint 1", "user_id": 7, "data": "2026-12-01"}])
        exec_insert_resp = MagicMock(data=[{"id": 2, "titulo": "Sprint 1 (Cópia)"}])
        empty_resp = MagicMock(data=[])

        def _table(name: str):
            tbl = MagicMock()
            if name == "execucoes":
                tbl.select.return_value.order.return_value.execute.return_value = exec_list_resp
                tbl.select.return_value.eq.return_value.order.return_value.execute.return_value = exec_list_resp
                tbl.insert.return_value.execute.return_value = exec_insert_resp
            else:
                tbl.select.return_value.eq.return_value.order.return_value.execute.return_value = empty_resp
            return tbl

        client = MagicMock()
        client.table.side_effect = _table
        render_sidebar(client, {"id": 7, "nome": "Ana", "pode_ver_todos": True})

    at_sb = AppTest.from_function(_run_sidebar)
    at_sb.run()
    assert not at_sb.exception
    clone_btn = next(b for b in at_sb.button if "Clonar Ciclo" in b.label)
    clone_btn.click().run()
    assert not at_sb.exception
    assert any("Ciclo #2 clonado" in msg.value for msg in at_sb.success)

    def _run_clone_tests():
        from unittest.mock import MagicMock
        import pandas as pd
        from app.ui.tabs.execution import render_execution_tab

        src_resp = MagicMock(
            data=[
                {
                    "test_id": "CT-001",
                    "funcionalidade": "Auth",
                    "titulo": "Login",
                    "passos": "1",
                    "esperado": "OK",
                    "status": "OK",
                    "observacao": "Obs",
                }
            ]
        )
        dest_resp = MagicMock(data=[{"test_id": "CT-001"}])
        client = MagicMock()
        tbl = client.table.return_value
        tbl.select.return_value.eq.return_value.in_.return_value.order.return_value.execute.return_value = src_resp
        tbl.select.return_value.eq.return_value.execute.return_value = dest_resp
        tbl.insert.return_value.execute.return_value = MagicMock(data=[])

        df_t = pd.DataFrame(
            [{"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "Login", "Passos": "1", "Esperado": "OK", "Status": "OK", "Observacao": "Obs"}]
        )
        render_execution_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_testes=df_t)

    at_ct = AppTest.from_function(_run_clone_tests)
    at_ct.run()
    assert not at_ct.exception
    at_ct.session_state["pdf_final"] = {"exec_id": 1, "bytes": b"%PDF-old"}
    ms = next(m for m in at_ct.multiselect if "Clonar" in m.label)
    ms.select("CT-001")
    clone_tests_btn = next(b for b in at_ct.button if "Clonar Selecionados" in b.label)
    clone_tests_btn.click().run()
    assert not at_ct.exception
    assert "pdf_final" not in at_ct.session_state
    assert any("CT-002" in msg.value for msg in at_ct.success)


def test_batch_import_sections_render_in_criteria_and_execution_tabs() -> None:
    def _run_tabs_with_import():
        from unittest.mock import MagicMock
        import pandas as pd
        from app.ui.tabs.criteria import render_criteria_tab
        from app.ui.tabs.execution import render_execution_tab

        client = MagicMock()
        render_criteria_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_crits=pd.DataFrame())
        render_execution_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_testes=pd.DataFrame())

    at = AppTest.from_function(_run_tabs_with_import)
    at.run()
    assert not at.exception
    assert any("Importar Critérios" in exp.label for exp in at.expander)
    assert any("Importar Casos de Teste" in exp.label for exp in at.expander)


def test_execution_tab_filters_quick_execution_bug_shortcut_and_evidence_uploader() -> None:
    def _run_agile_execution():
        from unittest.mock import MagicMock
        import pandas as pd
        import streamlit as st
        from app.ui.tabs.execution import render_execution_tab

        calls_log = st.session_state.setdefault("calls_log", [])
        client = MagicMock()

        def _table(name: str):
            tbl = MagicMock()

            def _update(payload):
                calls_log.append((f"{name}.update", payload))
                return tbl

            def _insert(payload):
                calls_log.append((f"{name}.insert", payload))
                return tbl

            tbl.update.side_effect = _update
            tbl.insert.side_effect = _insert
            tbl.eq.return_value = tbl
            tbl.execute.return_value = MagicMock(data=[])
            return tbl

        client.table.side_effect = _table
        if not st.session_state.get("_seeded_pdf_cache"):
            st.session_state["_seeded_pdf_cache"] = True
            st.session_state["pdf_final"] = {"exec_id": 1, "bytes": b"%PDF-old"}

        df_t = pd.DataFrame(
            [
                {
                    "ID": "CT-001",
                    "Funcionalidade": "Auth",
                    "Titulo": "Login válido",
                    "Passos": "1. Entrar",
                    "Esperado": "Painel",
                    "Status": "Pendente",
                    "Observacao": "",
                },
                {
                    "ID": "CT-002",
                    "Funcionalidade": "Pagamentos",
                    "Titulo": "Checkout cartão",
                    "Passos": "1. Pagar",
                    "Esperado": "Aprovado",
                    "Status": "Pendente",
                    "Observacao": "",
                },
            ]
        )
        render_execution_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_testes=df_t)

    at = AppTest.from_function(_run_agile_execution)
    at.run()
    assert not at.exception
    assert any("Exibindo 2 de 2 casos" in cap.value for cap in at.caption)
    assert any("Anexar Evidência ao Caso" in btn.label for btn in at.button)

    # Filtra por módulo Pagamentos -> reduz para CT-002
    mod_sb = next(sb for sb in at.selectbox if sb.label == "Filtrar por Módulo")
    mod_sb.select("Pagamentos").run()
    assert not at.exception
    assert any("Exibindo 1 de 2 casos" in cap.value for cap in at.caption)

    # Altera status para Falha e registra observação via Execução Rápida
    status_sb = next(sb for sb in at.selectbox if sb.label == "Status do Caso")
    status_sb.select("Falha").run()
    assert not at.exception

    obs_ta = next(ta for ta in at.text_area if ta.label == "Observação da Execução")
    obs_ta.set_value("Erro 500 ao confirmar pagamento")
    save_quick_btn = next(btn for btn in at.button if btn.label == "Atualizar Status e Observação")
    save_quick_btn.click().run()
    assert not at.exception
    assert any("CT-002 atualizado para 'Falha'" in s.value for s in at.success)
    assert "pdf_final" not in at.session_state
    assert ("casos_teste.update", {"status": "Falha", "observacao": "Erro 500 ao confirmar pagamento"}) in at.session_state["calls_log"]

    # Aciona atalho de registrar bug da falha
    bug_btn = next(btn for btn in at.button if btn.label == "Registrar Bug da Falha")
    bug_btn.click().run()
    assert not at.exception
    assert any("Bug registrado para o caso CT-002!" in s.value for s in at.success)
    assert any(
        action == "bugs.insert" and payload["funcionalidade"] == "Pagamentos" and "CT-002" in payload["titulo"]
        for action, payload in at.session_state["calls_log"]
    )


def test_traceability_ui_in_criteria_and_execution_tabs() -> None:
    def _run_criteria_traceability():
        from unittest.mock import MagicMock
        import pandas as pd
        import streamlit as st
        from app.ui.tabs.criteria import render_criteria_tab

        calls_log = st.session_state.setdefault("crit_calls", [])
        if not st.session_state.get("_seeded_pdf_crit"):
            st.session_state["_seeded_pdf_crit"] = True
            st.session_state["pdf_final"] = {"exec_id": 1, "bytes": b"%PDF-old"}

        client = MagicMock()

        def _table(name: str):
            tbl = MagicMock()

            def _insert(payload):
                calls_log.append((f"{name}.insert", payload))
                return tbl

            tbl.select.return_value = tbl
            tbl.eq.return_value = tbl
            tbl.insert.side_effect = _insert
            tbl.delete.return_value = tbl
            tbl.in_.return_value = tbl
            tbl.execute.return_value = MagicMock(data=[])
            return tbl

        client.table.side_effect = _table

        df_c = pd.DataFrame(
            [
                {"ID": "CA-001", "Funcionalidade": "Auth", "Descricao": "Login", "Tipo": "Func", "Prioridade": "Alta", "Responsavel": "QA", "Status": "OK"},
                {"ID": "CA-002", "Funcionalidade": "Pix", "Descricao": "Transferência", "Tipo": "Func", "Prioridade": "Alta", "Responsavel": "QA", "Status": "Pendente"},
            ]
        )
        df_t = pd.DataFrame(
            [
                {"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "Login válido", "Passos": "", "Esperado": "", "Status": "OK", "Observacao": ""},
                {"ID": "CT-002", "Funcionalidade": "Pix", "Titulo": "Pix inválido", "Passos": "", "Esperado": "", "Status": "Falha", "Observacao": ""},
            ]
        )
        links = [{"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"}]
        render_criteria_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_crits=df_c, df_testes=df_t, links=links)

    at_c = AppTest.from_function(_run_criteria_traceability)
    at_c.run()
    assert not at_c.exception
    assert any("1/2 critérios vinculados" in cap.value for cap in at_c.caption)

    # Filtra somente critérios sem vínculo -> mostra apenas CA-002 na grade de cobertura
    chk_crit = next(cb for cb in at_c.checkbox if cb.label == "Somente sem vínculo")
    chk_crit.check().run()
    assert not at_c.exception
    assert at_c.dataframe[0].value["ID"].tolist() == ["CA-002"]

    # Associa CT-002 ao critério CA-001 e valida invalidação do PDF
    ms_tests = next(ms for ms in at_c.multiselect if ms.label == "Casos de Teste Vinculados")
    ms_tests.select("CT-002")
    save_crit_links = next(btn for btn in at_c.button if btn.label == "Salvar Vínculos do Critério")
    save_crit_links.click().run()
    assert not at_c.exception
    assert "pdf_final" not in at_c.session_state
    assert any("Vínculos de CA-001 atualizados" in s.value for s in at_c.success)

    def _run_execution_traceability():
        from unittest.mock import MagicMock
        import pandas as pd
        import streamlit as st
        from app.ui.tabs.execution import render_execution_tab

        calls_log = st.session_state.setdefault("exec_link_calls", [])
        if not st.session_state.get("_seeded_pdf_exec"):
            st.session_state["_seeded_pdf_exec"] = True
            st.session_state["pdf_final"] = {"exec_id": 1, "bytes": b"%PDF-old"}

        client = MagicMock()

        def _table(name: str):
            tbl = MagicMock()

            def _insert(payload):
                calls_log.append((f"{name}.insert", payload))
                return tbl

            tbl.select.return_value = tbl
            tbl.eq.return_value = tbl
            tbl.insert.side_effect = _insert
            tbl.delete.return_value = tbl
            tbl.in_.return_value = tbl
            tbl.execute.return_value = MagicMock(data=[])
            return tbl

        client.table.side_effect = _table

        df_c = pd.DataFrame(
            [
                {"ID": "CA-001", "Funcionalidade": "Auth", "Descricao": "Login", "Tipo": "Func", "Prioridade": "Alta", "Responsavel": "QA", "Status": "OK"},
                {"ID": "CA-002", "Funcionalidade": "Pix", "Descricao": "Pix", "Tipo": "Func", "Prioridade": "Alta", "Responsavel": "QA", "Status": "Pendente"},
            ]
        )
        df_t = pd.DataFrame(
            [
                {"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "Login válido", "Passos": "", "Esperado": "", "Status": "OK", "Observacao": ""},
                {"ID": "CT-002", "Funcionalidade": "Pix", "Titulo": "Pix sem vínculo", "Passos": "", "Esperado": "", "Status": "Pendente", "Observacao": ""},
            ]
        )
        links = [{"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"}]
        evs = [{"id": 10, "exec_id": 1, "test_id": "CT-002", "caminho": "https://cdn.test/1/CT-002_erro.png", "data": "2026-12-06"}]
        render_execution_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_testes=df_t, df_crits=df_c, links=links, evidences=evs)

    at_e = AppTest.from_function(_run_execution_traceability)
    at_e.run()
    assert not at_e.exception

    # Filtro "Somente sem critério vinculado" isola CT-002
    chk_exec = next(cb for cb in at_e.checkbox if cb.label == "Somente sem critério vinculado")
    chk_exec.check().run()
    assert not at_e.exception
    assert any("Exibindo 1 de 2 casos" in cap.value for cap in at_e.caption)
    assert any("CT-002_erro.png" in cap.value for cap in at_e.caption)

    # Associa múltiplos critérios (CA-001 e CA-002) a CT-002 na Execução Rápida
    ms_crits = next(ms for ms in at_e.multiselect if ms.label == "Critérios de Aceite Vinculados")
    ms_crits.select("CA-001").select("CA-002")
    save_exec_links = next(btn for btn in at_e.button if btn.label == "Salvar Vínculos de Critérios")
    save_exec_links.click().run()
    assert not at_e.exception
    assert "pdf_final" not in at_e.session_state
    assert any("Vínculos do caso CT-002 atualizados" in s.value for s in at_e.success)


def test_evidences_tab_contextual_navigation_and_resilient_legacy_handling() -> None:
    def _run_navigation_and_evidences():
        import io
        from unittest.mock import MagicMock
        import pandas as pd
        from PIL import Image
        import streamlit as st
        from app.ui.tabs.evidences import render_evidences_tab
        from app.ui.tabs.execution import render_execution_tab

        buf = io.BytesIO()
        Image.new("RGB", (16, 16), color=(75, 76, 106)).save(buf, format="PNG")
        png_bytes = buf.getvalue()

        def _fake_http_get(url: str, timeout: int = 10):
            resp = MagicMock()
            if "ok.png" in url:
                resp.content = png_bytes
                resp.headers = {"Content-Type": "image/png"}
                resp.raise_for_status.return_value = None
                return resp
            resp.content = b"<html>corrompido</html>"
            resp.headers = {"Content-Type": "image/png"}
            resp.raise_for_status.return_value = None
            return resp

        client = MagicMock()
        df_t = pd.DataFrame(
            [
                {"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "Login", "Passos": "", "Esperado": "", "Status": "OK", "Observacao": ""},
                {"ID": "CT-002", "Funcionalidade": "Pix", "Titulo": "Transferência", "Passos": "", "Esperado": "", "Status": "Falha", "Observacao": ""},
            ]
        )
        evs = [
            {"id": 1, "exec_id": 1, "test_id": "CT-001", "caminho": "https://cdn.test/1/CT-001_legacy_bad.png", "data": "2026-12-01"},
            {"id": 2, "exec_id": 1, "test_id": "CT-002", "caminho": "https://cdn.test/1/CT-002_ok.png", "data": "2026-12-06"},
        ]

        tabs = st.tabs(["Execução", "Evidências"], key="main_tabs", on_change="rerun")
        with tabs[0]:
            render_execution_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_testes=df_t, evidences=evs)
        with tabs[1]:
            render_evidences_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_testes=df_t, evidences=evs, http_get=_fake_http_get)

    at = AppTest.from_function(_run_navigation_and_evidences)
    at.run()
    assert not at.exception

    # Seleciona CT-002 na Execução Rápida e aciona abertura na aba Evidências
    quick_sb = next(sb for sb in at.selectbox if sb.label == "Caso de Teste em Execução")
    quick_sb.select("CT-002").run()
    assert not at.exception

    open_ev_btn = next(btn for btn in at.button if btn.label == "🔍 Abrir na Aba Evidências")
    open_ev_btn.click().run()
    assert not at.exception
    assert at.session_state["main_tabs"] == "Evidências"

    # Aba Evidências preserva CT-002 filtrado (1 de 2 evidências) e exibe imagem + download válido
    ev_case_sb = next(sb for sb in at.selectbox if sb.label == "Filtrar por Caso de Teste")
    assert ev_case_sb.value == "CT-002"
    assert any("Exibindo 1 de 2 evidência(s)" in cap.value for cap in at.caption)
    assert len(at.image) == 1
    assert any("Baixar Evidência" in btn.label for btn in at.download_button)

    # Ao ampliar para "Todos", o anexo legado inválido CT-001 gera warning sem quebrar a página
    ev_case_sb.select("Todos").run()
    assert not at.exception
    assert any("Exibindo 2 de 2 evidência(s)" in cap.value for cap in at.caption)
    assert any("CT-001_legacy_bad.png" in w.value for w in at.warning)

    # Filtro por status "Falha" isola novamente CT-002
    ev_status_sb = next(sb for sb in at.selectbox if sb.label == "Filtrar por Status do Caso")
    ev_status_sb.select("Falha").run()
    assert not at.exception
    assert any("Exibindo 1 de 2 evidência(s)" in cap.value for cap in at.caption)


def test_state_sync_helper_updates_only_on_server_signature_change() -> None:
    def _run_sync():
        import streamlit as st
        from app.ui.components.state_sync import sync_widget_state

        server_links = st.session_state.setdefault("server_links", ["CT-001"])
        sync_widget_state("sync_ms", server_links, tuple(sorted(server_links)))
        chosen = st.multiselect("Casos", ["CT-001", "CT-002", "CT-003"], key="sync_ms")

        server_status = st.session_state.setdefault("server_status", "Pendente")
        sync_widget_state("sync_sb", server_status, server_status)
        status = st.selectbox("Status", ["Pendente", "OK", "Falha"], key="sync_sb")

        server_obs = st.session_state.setdefault("server_obs", "")
        sync_widget_state("sync_ta", server_obs, server_obs)
        obs = st.text_area("Obs", key="sync_ta")

        st.caption(f"STATE={chosen}|{status}|{obs}")
        if st.button("Simular Atualização Externa"):
            st.session_state["server_links"] = ["CT-001", "CT-002"]
            st.session_state["server_status"] = "Falha"
            st.session_state["server_obs"] = "Atualizado na grade"
            st.rerun()

    at = AppTest.from_function(_run_sync)
    at.run()
    assert not at.exception
    assert any("STATE=['CT-001']|Pendente|" in cap.value for cap in at.caption)

    # Edição local sem mudança no servidor deve ser preservada entre reruns
    at.multiselect[0].select("CT-003").run()
    assert not at.exception
    assert any("STATE=['CT-001', 'CT-003']|Pendente|" in cap.value for cap in at.caption)

    # Quando o dado persistido no servidor muda, o estado do widget sincroniza imediatamente
    at.button[0].click().run()
    assert not at.exception
    assert any("STATE=['CT-001', 'CT-002']|Falha|Atualizado na grade" in cap.value for cap in at.caption)


def test_evidence_uploader_reruns_invalidates_pdf_and_refreshes_listing() -> None:
    def _run_uploader():
        from unittest.mock import MagicMock
        import streamlit as st
        from app.ui.components.evidence_uploader import render_evidence_uploader

        persisted_evs = st.session_state.setdefault("persisted_evs", [])
        if not st.session_state.get("_seeded_pdf_up"):
            st.session_state["_seeded_pdf_up"] = True
            st.session_state["pdf_final"] = {"exec_id": 1, "bytes": b"%PDF-old"}

        def _insert(payload):
            persisted_evs.append(payload)
            tbl = MagicMock()
            tbl.execute.return_value = MagicMock(data=[payload])
            return tbl

        client = MagicMock()
        bucket = client.storage.from_.return_value
        bucket.upload.return_value = None
        bucket.get_public_url.return_value = "https://cdn.test/1/CT-001_tela.png"
        client.table.return_value.insert.side_effect = _insert

        st.caption(f"EV_COUNT={len(persisted_evs)}")
        render_evidence_uploader(
            client=client,
            exec_id=1,
            test_ids=["CT-001"],
            key_prefix="test_up",
        )

    import io
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (10, 10), color=(0, 128, 255)).save(buf, format="PNG")
    png_bytes = buf.getvalue()

    at = AppTest.from_function(_run_uploader)
    at.run()
    assert not at.exception
    assert any("EV_COUNT=0" in cap.value for cap in at.caption)

    at.file_uploader[0].upload("tela.png", png_bytes, "image/png").run()
    submit_btn = next(b for b in at.button if b.label == "Vincular ao Caso de Teste")
    submit_btn.click().run()

    assert not at.exception
    assert "pdf_final" not in at.session_state
    assert any("Evidência salva no Storage!" in s.value for s in at.success)
    assert any("EV_COUNT=1" in cap.value for cap in at.caption)


def test_cross_tab_multiselect_sync_grid_rerun_and_pdf_invalidation() -> None:
    def _run_cross_tab():
        from unittest.mock import MagicMock
        import pandas as pd
        import streamlit as st
        from app.ui.tabs.criteria import render_criteria_tab
        from app.ui.tabs.execution import render_execution_tab

        links_store = st.session_state.setdefault(
            "shared_links",
            [{"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"}],
        )
        df_c_store = st.session_state.setdefault(
            "shared_df_c",
            pd.DataFrame(
                [
                    {"ID": "CA-001", "Funcionalidade": "Auth", "Descricao": "Login", "Tipo": "Func", "Prioridade": "Alta", "Responsavel": "QA", "Status": "OK"},
                    {"ID": "CA-002", "Funcionalidade": "Pix", "Descricao": "Transferência", "Tipo": "Func", "Prioridade": "Alta", "Responsavel": "QA", "Status": "Pendente"},
                ]
            ),
        )
        df_t_store = st.session_state.setdefault(
            "shared_df_t",
            pd.DataFrame(
                [
                    {"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "Login válido", "Passos": "", "Esperado": "", "Status": "OK", "Observacao": ""},
                    {"ID": "CT-002", "Funcionalidade": "Pix", "Titulo": "Pix válido", "Passos": "", "Esperado": "", "Status": "Pendente", "Observacao": ""},
                ]
            ),
        )
        if not st.session_state.get("_seeded_pdf_cross"):
            st.session_state["_seeded_pdf_cross"] = True
            st.session_state["pdf_final"] = {"exec_id": 1, "bytes": b"%PDF-old"}

        def _table(name: str):
            tbl = MagicMock()
            if name == "criterio_caso_vinculos":
                state = {"owner": None, "val": None, "targets": None}

                def _eq(col, val):
                    if col in {"crit_id", "test_id"}:
                        state["owner"] = col
                        state["val"] = val
                    return tbl

                def _in(col, vals):
                    state["targets"] = set(vals)
                    return tbl

                def _insert(payload):
                    for row in payload:
                        if not any(
                            r["crit_id"] == row["crit_id"] and r["test_id"] == row["test_id"]
                            for r in links_store
                        ):
                            links_store.append(dict(row))
                    return tbl

                def _delete():
                    state["deleting"] = True
                    return tbl

                def _select(field):
                    state["select"] = field
                    return tbl

                def _execute():
                    if state.get("deleting") and state.get("targets"):
                        other = "test_id" if state["owner"] == "crit_id" else "crit_id"
                        links_store[:] = [
                            r for r in links_store
                            if not (r[state["owner"]] == state["val"] and r[other] in state["targets"])
                        ]
                        return MagicMock(data=[])
                    if state.get("owner") == "crit_id":
                        return MagicMock(data=[{"test_id": r["test_id"]} for r in links_store if r["crit_id"] == state["val"]])
                    if state.get("owner") == "test_id":
                        return MagicMock(data=[{"crit_id": r["crit_id"]} for r in links_store if r["test_id"] == state["val"]])
                    return MagicMock(data=list(links_store))

                tbl.select.side_effect = _select
                tbl.eq.side_effect = _eq
                tbl.in_.side_effect = _in
                tbl.insert.side_effect = _insert
                tbl.delete.side_effect = _delete
                tbl.execute.side_effect = _execute
            elif name == "criterios":
                tbl.select.return_value.eq.return_value.execute.return_value = MagicMock(
                    data=[{"crit_id": cid} for cid in df_c_store["ID"].tolist()]
                )
                tbl.insert.return_value.execute.return_value = MagicMock(data=[])
            elif name == "casos_teste":
                tbl.select.return_value.eq.return_value.execute.return_value = MagicMock(
                    data=[{"test_id": tid} for tid in df_t_store["ID"].tolist()]
                )
                tbl.insert.return_value.execute.return_value = MagicMock(data=[])
            return tbl

        client = MagicMock()
        client.table.side_effect = _table

        tabs = st.tabs(["Critérios", "Execução"], key="main_tabs", on_change="rerun")
        with tabs[0]:
            render_criteria_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_crits=df_c_store, df_testes=df_t_store, links=links_store)
        with tabs[1]:
            render_execution_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_testes=df_t_store, df_crits=df_c_store, links=links_store)

        if st.button("Simular Edição Externa CT-002"):
            st.session_state["shared_df_t"].loc[
                st.session_state["shared_df_t"]["ID"] == "CT-002", ["Status", "Observacao"]
            ] = ["Falha", "Atualizado externamente"]
            st.rerun()

    at = AppTest.from_function(_run_cross_tab)
    at.run()
    assert not at.exception
    # Garante que CT-002 já renderizou seu quick_crits/quick_status/quick_obs antes da alteração na aba Critérios
    quick_sb = next(sb for sb in at.selectbox if sb.label == "Caso de Teste em Execução")
    quick_sb.select("CT-002").run()
    assert not at.exception
    ms_exec = next(ms for ms in at.multiselect if ms.label == "Critérios de Aceite Vinculados")
    assert ms_exec.value == []

    # Na aba Critérios, vincula CT-002 ao critério CA-001 e salva
    ms_crit = next(ms for ms in at.multiselect if ms.label == "Casos de Teste Vinculados")
    ms_crit.select("CT-002")
    save_crit_btn = next(b for b in at.button if b.label == "Salvar Vínculos do Critério")
    save_crit_btn.click().run()
    assert not at.exception
    assert "pdf_final" not in at.session_state

    # Multiselect de Execução Rápida de CT-002 deve refletir imediatamente CA-001
    ms_exec_after = next(ms for ms in at.multiselect if ms.label == "Critérios de Aceite Vinculados")
    assert ms_exec_after.value == ["CA-001"]

    # Criação vazia em Critérios invalida pdf_final
    at.session_state["pdf_final"] = {"exec_id": 1, "bytes": b"%PDF-seeded"}
    new_crit_btn = next(b for b in at.button if b.label == "➕ Novo Critério")
    new_crit_btn.click().run()
    assert not at.exception
    assert "pdf_final" not in at.session_state

    # Salvamento da grade de Critérios e Execução executa rerun com flash e invalida pdf_final
    at.session_state["pdf_final"] = {"exec_id": 1, "bytes": b"%PDF-seeded"}
    save_c_btn = next(b for b in at.button if b.label == "Salvar Critérios")
    save_c_btn.click().run()
    assert not at.exception
    assert "pdf_final" not in at.session_state
    assert any("Sincronizado!" in s.value for s in at.success)

    at.session_state["pdf_final"] = {"exec_id": 1, "bytes": b"%PDF-seeded"}
    save_t_btn = next(b for b in at.button if b.label == "Salvar Execução")
    save_t_btn.click().run()
    assert not at.exception
    assert "pdf_final" not in at.session_state
    assert any("Sincronizado!" in s.value for s in at.success)

    # Atualização externa de CT-002 sincroniza quick_status e quick_obs imediatamente
    sim_btn = next(b for b in at.button if b.label == "Simular Edição Externa CT-002")
    sim_btn.click().run()
    assert not at.exception
    quick_status_sb = next(sb for sb in at.selectbox if sb.label == "Status do Caso")
    quick_obs_ta = next(ta for ta in at.text_area if ta.label == "Observação da Execução")
    assert quick_status_sb.value == "Falha"
    assert quick_obs_ta.value == "Atualizado externamente"


def test_evidences_tab_upload_refresh_and_clean_download_filename() -> None:
    def _run_evidences_upload():
        import io
        from unittest.mock import MagicMock
        import pandas as pd
        from PIL import Image
        import streamlit as st
        from app.ui.tabs.evidences import render_evidences_tab

        buf = io.BytesIO()
        Image.new("RGB", (12, 12), color=(10, 20, 30)).save(buf, format="PNG")
        png_bytes = buf.getvalue()

        evs_store = st.session_state.setdefault(
            "evs_store",
            [{"id": 42, "exec_id": 1, "test_id": "CT-002", "caminho": "https://cdn.test/1/CT-002_ok.png", "data": "2026-12-06"}],
        )

        def _fake_http_get(url: str, timeout: int = 10):
            resp = MagicMock()
            resp.content = png_bytes
            resp.headers = {"Content-Type": "image/png"}
            resp.raise_for_status.return_value = None
            return resp

        def _insert(payload):
            evs_store.append({"id": len(evs_store) + 50, **payload})
            tbl = MagicMock()
            tbl.execute.return_value = MagicMock(data=[payload])
            return tbl

        client = MagicMock()
        bucket = client.storage.from_.return_value
        bucket.upload.return_value = None
        bucket.get_public_url.return_value = "https://cdn.test/1/CT-001_novo.png"
        client.table.return_value.insert.side_effect = _insert

        df_t = pd.DataFrame(
            [
                {"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "Login", "Passos": "", "Esperado": "", "Status": "OK", "Observacao": ""},
                {"ID": "CT-002", "Funcionalidade": "Pix", "Titulo": "Pix", "Passos": "", "Esperado": "", "Status": "Falha", "Observacao": ""},
            ]
        )
        render_evidences_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_testes=df_t, evidences=evs_store, http_get=_fake_http_get)

    import io
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (12, 12), color=(10, 20, 30)).save(buf, format="PNG")
    png_bytes = buf.getvalue()

    at = AppTest.from_function(_run_evidences_upload)
    at.run()
    assert not at.exception
    assert any("Exibindo 1 de 1 evidência(s)" in cap.value for cap in at.caption)
    # Chave estável baseada no id do registro (ev_tab_dl_1_42) e rótulo válido
    assert at.download_button[0].proto.label == "Baixar Evidência"
    assert "ev_tab_dl_1_42" in at.download_button[0].proto.id

    # Envia nova evidência pela própria aba Evidências -> recarrega e exibe 2 de 2 imediatamente
    at.file_uploader[0].upload("novo.png", png_bytes, "image/png").run()
    save_ev_btn = next(b for b in at.button if b.label == "Salvar Nova Evidência")
    save_ev_btn.click().run()
    assert not at.exception
    assert any("Evidência salva no Storage!" in s.value for s in at.success)
    assert any("Exibindo 2 de 2 evidência(s)" in cap.value for cap in at.caption)


def test_sidebar_search_archived_create_and_edit_metadata_invalidates_pdf() -> None:
    def _run_sidebar_mgmt():
        from unittest.mock import MagicMock
        import streamlit as st
        from app.ui.sidebar import render_sidebar

        cycles_store = st.session_state.setdefault(
            "cycles_store",
            [
                {
                    "id": 1,
                    "titulo": "Sprint Ativa Portal",
                    "user_id": 7,
                    "data": "2026-12-05",
                    "projeto": "Portal B2B",
                    "status_ciclo": "Em Andamento",
                    "descricao": "Escopo inicial",
                },
                {
                    "id": 2,
                    "titulo": "Sprint Antiga Mobile",
                    "user_id": 7,
                    "data": "2026-11-01",
                    "projeto": "App Mobile",
                    "status_ciclo": "Arquivado",
                    "descricao": "Histórico",
                },
            ],
        )
        update_calls = st.session_state.setdefault("cycle_update_calls", [])
        if not st.session_state.get("_seeded_pdf_sb"):
            st.session_state["_seeded_pdf_sb"] = True
            st.session_state["pdf_final"] = {"exec_id": 1, "bytes": b"%PDF-old"}

        def _table(name: str):
            tbl = MagicMock()
            if name == "execucoes":
                tbl.select.return_value.order.return_value.execute.side_effect = lambda: MagicMock(
                    data=list(cycles_store)
                )
                tbl.select.return_value.eq.return_value.order.return_value.execute.side_effect = lambda: MagicMock(
                    data=list(cycles_store)
                )

                def _insert(payload):
                    new_id = max(r["id"] for r in cycles_store) + 1
                    cycles_store.append({"id": new_id, **payload})
                    ins = MagicMock()
                    ins.execute.return_value = MagicMock(data=[{"id": new_id, **payload}])
                    return ins

                def _update(payload):
                    update_calls.append(payload)
                    for row in cycles_store:
                        if row["id"] == 1:
                            row.update(payload)
                    upd = MagicMock()
                    upd.eq.return_value.execute.return_value = MagicMock(data=[payload])
                    return upd

                tbl.insert.side_effect = _insert
                tbl.update.side_effect = _update
            else:
                tbl.select.return_value.eq.return_value.order.return_value.execute.return_value = MagicMock(data=[])
            return tbl

        client = MagicMock()
        client.table.side_effect = _table
        exec_id, titulo = render_sidebar(client, {"id": 7, "nome": "Ana", "pode_ver_todos": True})
        st.caption(f"ACTIVE_CYCLE={exec_id}|{titulo}")

    at = AppTest.from_function(_run_sidebar_mgmt)
    at.run()
    assert not at.exception
    # Por padrão, ciclo arquivado fica oculto e o ativo é selecionado
    assert any("ACTIVE_CYCLE=1|Sprint Ativa Portal" in cap.value for cap in at.caption)
    assert at.session_state["active_cycle_meta"]["projeto"] == "Portal B2B"

    # Editar metadados do ciclo ativo deve atualizar dados e invalidar pdf_final
    edit_title_input = next(ti for ti in at.text_input if ti.label == "Título do Ciclo *")
    edit_title_input.set_value("Sprint Ativa Portal Revisada")
    edit_proj_input = next(ti for ti in at.text_input if ti.label == "Projeto / Produto")
    edit_proj_input.set_value("Portal B2B v2")
    save_meta_btn = next(b for b in at.button if b.label == "Salvar Metadados do Ciclo")
    save_meta_btn.click().run()
    assert not at.exception
    assert "pdf_final" not in at.session_state
    assert any("Dados do ciclo atualizados!" in s.value for s in at.success)
    assert at.session_state["cycle_update_calls"][-1]["projeto"] == "Portal B2B v2"

    # Incluir ciclos arquivados + busca textual por "Mobile"
    show_arch_cb = next(cb for cb in at.checkbox if cb.label == "Incluir ciclos arquivados")
    show_arch_cb.check().run()
    search_ti = next(ti for ti in at.text_input if ti.label == "Buscar Ciclo / Projeto")
    search_ti.set_value("Mobile").run()
    assert not at.exception
    assert any("ACTIVE_CYCLE=2|Sprint Antiga Mobile" in cap.value for cap in at.caption)

    # Limpa busca e testa criação de novo ciclo com projeto
    search_ti = next(ti for ti in at.text_input if ti.label == "Buscar Ciclo / Projeto")
    search_ti.set_value("").run()
    new_title_ti = next(ti for ti in at.text_input if ti.label == "Título do Novo Ciclo")
    new_title_ti.set_value("Sprint 3 Pagamentos")
    new_proj_ti = next(ti for ti in at.text_input if ti.label == "Projeto / Produto (opcional)")
    new_proj_ti.set_value("Checkout")
    create_btn = next(b for b in at.button if b.label == "Criar Ciclo")
    create_btn.click().run()
    assert not at.exception
    assert any("Ciclo criado com sucesso!" in s.value for s in at.success)


def test_qa_governance_main_passes_context_and_renders_full_cycle_header(monkeypatch) -> None:
    from unittest.mock import MagicMock

    long_title = "Sprint 42 — Validação Integrada do Fluxo Completo de Pagamentos Internacionais e Conciliação"

    def _table(name: str):
        tbl = MagicMock()
        if name == "execucoes":
            rows = [
                {
                    "id": 10,
                    "titulo": long_title,
                    "user_id": 1,
                    "data": "2026-12-07",
                    "projeto": "Core Pagamentos",
                    "status_ciclo": "Em Andamento",
                    "descricao": "Validação end-to-end",
                }
            ]
            tbl.select.return_value.order.return_value.execute.return_value = MagicMock(data=rows)
            tbl.select.return_value.eq.return_value.order.return_value.execute.return_value = MagicMock(data=rows)
        elif name == "criterios":
            tbl.select.return_value.eq.return_value.order.return_value.execute.return_value = MagicMock(
                data=[{"crit_id": "CA-001", "funcionalidade": "Pix", "descricao": "Validar Pix", "tipo": "Func", "prioridade": "Alta", "responsavel": "QA", "status": "OK"}]
            )
        elif name == "casos_teste":
            tbl.select.return_value.eq.return_value.order.return_value.execute.return_value = MagicMock(
                data=[{"test_id": "CT-001", "funcionalidade": "Pix", "titulo": "Pix OK", "passos": "1. Enviar", "esperado": "200", "status": "OK", "observacao": ""}]
            )
        elif name == "bugs":
            tbl.select.return_value.eq.return_value.order.return_value.execute.return_value = MagicMock(data=[])
        elif name == "evidencias":
            tbl.select.return_value.eq.return_value.order.return_value.execute.return_value = MagicMock(data=[])
        elif name == "criterio_caso_vinculos":
            tbl.select.return_value.eq.return_value.order.return_value.order.return_value.execute.return_value = MagicMock(
                data=[{"exec_id": 10, "crit_id": "CA-001", "test_id": "CT-001"}]
            )
        return tbl

    fake_client = MagicMock()
    fake_client.table.side_effect = _table
    monkeypatch.setattr("app.supabase_client.init_supabase_client", lambda *args, **kwargs: fake_client)

    at = AppTest.from_file(_ENTRYPOINT)
    at.secrets["SUPABASE_URL"] = "https://example.supabase.co"
    at.secrets["SUPABASE_KEY"] = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoiYW5vbiJ9.fake"
    at.session_state["user"] = {"id": 1, "nome": "Ana", "email": "ana@qa.test", "pode_ver_todos": True}
    at.run()

    assert not at.exception
    assert any(long_title in md.value for md in at.markdown)
    assert any("Core Pagamentos" in cap.value for cap in at.caption)
    assert any(m.label == "Cobertura Critérios" and m.value == "100%" for m in at.metric)


def test_charts_long_module_names_and_nan_normalization() -> None:
    df_long = pd.DataFrame(
        [
            {"ID": "CT-001", "Funcionalidade": "Autenticação Corporativa Multi-Tenant SSO", "Status": "OK"},
            {"ID": "CT-002", "Funcionalidade": "Autenticação Corporativa Multi-Tenant SSO", "Status": "Falha"},
            {"ID": "CT-003", "Funcionalidade": float("nan"), "Status": float("nan")},
            {"ID": "CT-004", "Funcionalidade": "Módulo 2", "Status": "OK"},
            {"ID": "CT-005", "Funcionalidade": "Módulo 3", "Status": "Pendente"},
            {"ID": "CT-006", "Funcionalidade": "Módulo 4", "Status": "Bloqueado"},
            {"ID": "CT-007", "Funcionalidade": "Módulo 5", "Status": "Em Execucao"},
            {"ID": "CT-008", "Funcionalidade": "Módulo 6", "Status": "N/A"},
        ]
    )
    fig_pie, fig_bar = build_execution_charts(df_long)

    pie_labels = list(fig_pie.data[0].labels)
    assert "Pendente" in pie_labels
    assert fig_bar.data[0].orientation == "h"

    full_names = [row[0] for trace in fig_bar.data for row in trace.customdata]
    assert "Autenticação Corporativa Multi-Tenant SSO" in full_names
    assert "Sem Módulo" in full_names

    pie_png, bar_png = export_execution_charts_png(df_long)
    assert isinstance(pie_png, bytes) and pie_png.startswith(b"\x89PNG\r\n\x1a\n")
    assert isinstance(bar_png, bytes) and bar_png.startswith(b"\x89PNG\r\n\x1a\n")

    df_bugs_nan = pd.DataFrame(
        [
            {"prioridade": float("nan"), "status": "", "status_integracao": None},
            {"prioridade": "Critica", "status": "Novo", "status_integracao": "Integrado"},
        ]
    )
    fig_prio, fig_status = build_bug_charts(df_bugs_nan)
    assert "Não Informada" in list(fig_prio.data[0].labels)
    assert "Nao Integrado" in [trace.name for trace in fig_status.data]


def test_dashboard_tab_full_data_ready_and_bugs_only_scenarios() -> None:
    def _run_full_blocked():
        import pandas as pd
        from app.ui.tabs.dashboard import render_dashboard_tab

        df_t = pd.DataFrame(
            [
                {"ID": "CT-001", "Funcionalidade": "Autenticação Corporativa Muito Longa", "Titulo": "Login", "Status": "OK"},
                {"ID": "CT-002", "Funcionalidade": "Pagamentos Pix", "Titulo": "Pix sem saldo", "Status": "Falha"},
            ]
        )
        df_c = pd.DataFrame(
            [
                {"ID": "CA-001", "Funcionalidade": "Autenticação Corporativa Muito Longa", "Descricao": "Login", "Status": "OK"},
                {"ID": "CA-002", "Funcionalidade": "Pagamentos Pix", "Descricao": "Pix", "Status": "Pendente"},
            ]
        )
        links = [{"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"}]
        df_b = pd.DataFrame(
            [
                {"id": 1, "titulo": "Erro 500 Pix", "funcionalidade": "Pagamentos Pix", "prioridade": "Critica", "status": "Novo", "status_integracao": "Nao Integrado"}
            ]
        )
        cycles_df = pd.DataFrame(
            [
                {"id": 1, "projeto": "Portal B2B", "titulo": "Sprint 10", "status_ciclo": "Em Andamento", "data": "2026-12-07"}
            ]
        )
        render_dashboard_tab(
            "Sprint 10 — Título Completo Sem Cortes",
            df_t,
            df_b,
            df_crits=df_c,
            links=links,
            evidences=[{"id": 1}],
            cycle_meta={"projeto": "Portal B2B", "status_ciclo": "Em Andamento", "data": "2026-12-07", "descricao": "Objetivo da sprint"},
            cycles_df=cycles_df,
        )

    at_full = AppTest.from_function(_run_full_blocked)
    at_full.run()
    assert not at_full.exception
    assert any("Com Bloqueios / Atenção" in md.value for md in at_full.markdown)
    assert any("Sprint 10 — Título Completo Sem Cortes" in md.value for md in at_full.markdown)
    assert any(m.label == "Cobertura Critérios" and m.value == "50%" for m in at_full.metric)
    assert len(at_full.dataframe) >= 2  # módulo + visão geral de ciclos

    def _run_ready():
        import pandas as pd
        from app.ui.tabs.dashboard import render_dashboard_tab

        df_t = pd.DataFrame([{"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "Login", "Status": "OK"}])
        render_dashboard_tab("Sprint OK", df_t, pd.DataFrame())

    at_ready = AppTest.from_function(_run_ready)
    at_ready.run()
    assert not at_ready.exception
    assert any("Apto para Liberação" in md.value for md in at_ready.markdown)

    def _run_bugs_only():
        import pandas as pd
        from app.ui.tabs.dashboard import render_dashboard_tab

        df_b = pd.DataFrame(
            [{"id": 1, "titulo": "Erro layout", "funcionalidade": "UI", "prioridade": "Alta", "status": "Novo", "status_integracao": "Nao Integrado"}]
        )
        render_dashboard_tab("Sprint Só Bugs", pd.DataFrame(), df_b)

    at_bugs = AppTest.from_function(_run_bugs_only)
    at_bugs.run()
    assert not at_bugs.exception
    assert any("Nenhum caso de teste" in info.value for info in at_bugs.info)
    assert any("Indicadores de Defeitos" in sub.value for sub in at_bugs.subheader)


def test_gerar_pdf_completo_long_texts_tokens_portrait_image_and_bugs(monkeypatch) -> None:
    import re
    import zlib

    portrait_buf = io.BytesIO()
    Image.new("RGB", (120, 960), color=(75, 76, 106)).save(portrait_buf, format="PNG")
    portrait_png = portrait_buf.getvalue()

    def _fake_http_get(url: str, timeout: int = 10):
        resp = MagicMock()
        resp.content = portrait_png
        resp.headers = {"Content-Type": "image/png"}
        resp.raise_for_status.return_value = None
        return resp

    long_token = "https://api.exemplo.interno/v2/autenticacao/oauth2/callback_token_" + ("x" * 90)
    long_crit_desc = (
        "O sistema deve garantir que todas as regras de validacao fiscal, conciliacao bancaria e "
        "auditoria contabil sejam aplicadas integralmente em lote sem truncamento de mensagens, "
        * 5
    ).strip() + f" FINAL_CRITERIO_INTEGRAL Referencia: {long_token}"
    assert len(long_crit_desc) > 500

    df_t = pd.DataFrame(
        [
            {
                "ID": "CT-001",
                "Funcionalidade": "Modulo de Conciliacao Financeira e Liquidacao Bancaria Internacional Avancada",
                "Titulo": "Validar processamento completo com payload extenso e tokens continuos sem quebra natural",
                "Passos": f"1. Acessar endpoint {long_token}\n2. Enviar lote com 500 transacoes",
                "Esperado": "Todas as transacoes liquidadas e auditadas corretamente sem erro de layout.",
                "Status": "Falha",
                "Observacao": f"Erro retornado no token {long_token}",
            }
        ]
    )
    df_c = pd.DataFrame(
        [
            {
                "ID": "CA-001",
                "Funcionalidade": "Conciliacao Financeira Avancada",
                "Descricao": long_crit_desc,
                "Tipo": "Funcional",
                "Prioridade": "Critica",
                "Responsavel": "QA",
                "Status": "Em Execucao",
            }
        ]
    )
    df_b = pd.DataFrame(
        [
            {
                "id": 99,
                "titulo": "Falha critica na liquidacao de lote internacional",
                "funcionalidade": "Conciliacao Financeira",
                "prioridade": "Critica",
                "ambiente": "Homologacao",
                "status": "Novo",
                "id_externo": "JIRA-4242",
                "status_integracao": "Integrado",
                "descricao": f"Stacktrace completo na URL {long_token}",
            }
        ]
    )
    links = [{"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"}]
    evs = [{"test_id": "CT-001", "caminho": "https://cdn.test/1/CT-001_retrato.png", "data": "2026-12-07"}]
    cycle_meta = {
        "projeto": "Plataforma Financeira Corporativa Global — Módulo Enterprise",
        "status_ciclo": "Em Andamento",
        "data": "2026-12-07",
        "descricao": "Ciclo extenso de validação integrada com múltiplos critérios, defeitos e evidências verticais.",
    }

    pie_png, bar_png = export_execution_charts_png(df_t)
    pdf_bytes = gerar_pdf_completo(
        ciclo_nome="Sprint 99 — Homologação Completa de Pagamentos e Auditoria Contábil Multi-Moeda",
        df_testes=df_t,
        df_crits=df_c,
        evs_data=evs,
        img_pie_path=pie_png,
        img_bar_path=bar_png,
        http_get=_fake_http_get,
        df_bugs=df_b,
        links=links,
        cycle_meta=cycle_meta,
    )
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 8000
    assert pdf_bytes.count(b"/Type /Page") >= 5

    # Valida também via helvetica (ASCII legível nos streams) que não há truncamento nem omissões
    monkeypatch.setattr("app.services.pdf_report._resolve_dejavu_font_dir", lambda: None)
    pdf_ascii = gerar_pdf_completo(
        ciclo_nome="Sprint 99",
        df_testes=df_t,
        df_crits=df_c,
        evs_data=evs,
        http_get=_fake_http_get,
        df_bugs=df_b,
        links=links,
        cycle_meta=cycle_meta,
    )
    decompressed_chunks: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_ascii, flags=re.DOTALL):
        try:
            decompressed_chunks.append(zlib.decompress(match.group(1)).decode("latin-1", "ignore"))
        except zlib.error:
            pass
    joined_streams = "\n".join(decompressed_chunks)
    assert "FINAL_CRITERIO_INTEGRAL" in joined_streams
    assert "JIRA-4242" in joined_streams
    assert "CT-001_retrato.png" in joined_streams
    assert "de 5" in joined_streams or "gina 1 de" in joined_streams


def test_export_tab_forwards_context_and_sanitizes_download_filename(monkeypatch) -> None:
    captured_calls: list[dict] = []

    def _fake_pdf(**kwargs):
        captured_calls.append(kwargs)
        return b"%PDF-mock-content"

    monkeypatch.setattr("app.ui.tabs.export.gerar_pdf_completo", _fake_pdf)
    monkeypatch.setattr("app.ui.tabs.export.export_execution_charts_png", lambda df: (None, None))

    def _run_export():
        from unittest.mock import MagicMock
        import pandas as pd
        from app.ui.tabs.export import render_export_tab

        long_special_title = (
            "Sprint / Homologação #42 🚀 — Fluxo Completo de Pagamentos Internacionais & Conciliação Bancária"
        )
        resp = MagicMock(data=[])
        client = MagicMock()
        client.table.return_value.select.return_value.eq.return_value.order.return_value.execute.return_value = resp

        df_t = pd.DataFrame(
            [{"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "Login", "Passos": "", "Esperado": "", "Status": "OK", "Observacao": ""}]
        )
        df_c = pd.DataFrame(
            [{"ID": "CA-001", "Funcionalidade": "Auth", "Descricao": "Login válido", "Prioridade": "Alta", "Status": "OK"}]
        )
        df_b = pd.DataFrame(
            [{"id": 1, "titulo": "Bug exemplo", "funcionalidade": "Auth", "prioridade": "Alta", "ambiente": "Homologação", "status": "Novo", "id_externo": "BUG-1", "status_integracao": "Integrado", "descricao": "Detalhe"}]
        )
        links = [{"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"}]
        meta = {"projeto": "Core", "status_ciclo": "Em Andamento", "data": "2026-12-07"}

        render_export_tab(
            client,
            exec_id=1,
            ciclo_ativo=long_special_title,
            df_testes=df_t,
            df_crits=df_c,
            df_bugs=df_b,
            links=links,
            cycle_meta=meta,
        )

    at = AppTest.from_function(_run_export)
    at.run()
    assert not at.exception

    gen_btn = next(b for b in at.button if "Gerar Relatório PDF" in b.label)
    gen_btn.click().run()
    assert not at.exception
    assert len(captured_calls) == 1
    assert captured_calls[0]["df_bugs"] is not None and len(captured_calls[0]["df_bugs"]) == 1
    assert captured_calls[0]["links"] == [{"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"}]
    assert captured_calls[0]["cycle_meta"]["projeto"] == "Core"

    dl_btn = next(b for b in at.download_button if b.label == "Baixar PDF")
    assert dl_btn.proto.label == "Baixar PDF"

    from app.services.qa_logic import build_cycle_pdf_filename

    expected_name = build_cycle_pdf_filename(
        "Sprint / Homologação #42 🚀 — Fluxo Completo de Pagamentos Internacionais & Conciliação Bancária"
    )
    assert expected_name.startswith("QA_")
    assert expected_name.endswith(".pdf")
    assert "/" not in expected_name
    assert len(expected_name) <= 67


def test_criteria_tab_filters_and_safe_merge_preserves_hidden_rows() -> None:
    def _run_criteria_filters():
        from unittest.mock import MagicMock
        import pandas as pd
        import streamlit as st
        from app.ui.tabs.criteria import render_criteria_tab

        saved_payloads = st.session_state.setdefault("crit_saved_payloads", [])
        client = MagicMock()

        def _table(name: str):
            tbl = MagicMock()
            tbl.select.return_value.eq.return_value.execute.return_value = MagicMock(
                data=[
                    {"crit_id": "CA-001", "funcionalidade": "Auth", "descricao": "Login", "tipo": "Func", "prioridade": "Alta", "responsavel": "QA", "status": "OK"},
                    {"crit_id": "CA-002", "funcionalidade": "Pix", "descricao": "Validar transferência Pix acima do limite diário", "tipo": "Func", "prioridade": "Critica", "responsavel": "Ana", "status": "Pendente"},
                ]
            )
            tbl.upsert.side_effect = lambda rows, **kw: saved_payloads.append(rows) or tbl
            tbl.delete.return_value = tbl
            tbl.eq.return_value = tbl
            tbl.in_.return_value = tbl
            tbl.execute.return_value = MagicMock(data=[])
            return tbl

        client.table.side_effect = _table

        df_c = pd.DataFrame(
            [
                {"ID": "CA-001", "Funcionalidade": "Auth", "Descricao": "Login", "Tipo": "Func", "Prioridade": "Alta", "Responsavel": "QA", "Status": "OK"},
                {"ID": "CA-002", "Funcionalidade": "Pix", "Descricao": "Validar transferência Pix acima do limite diário", "Tipo": "Func", "Prioridade": "Critica", "Responsavel": "Ana", "Status": "Pendente"},
            ]
        )
        links = [{"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"}]
        render_criteria_tab(client, exec_id=1, ciclo_ativo="Sprint 1", df_crits=df_c, links=links)

    at = AppTest.from_function(_run_criteria_filters)
    at.run()
    assert not at.exception
    assert any("Exibindo 2 de 2 critérios" in cap.value for cap in at.caption)

    mod_sb = next(sb for sb in at.selectbox if sb.label == "Filtrar por Módulo")
    mod_sb.select("Pix").run()
    assert not at.exception
    assert any("Exibindo 1 de 2 critérios" in cap.value for cap in at.caption)

    save_btn = next(b for b in at.button if b.label == "Salvar Critérios")
    save_btn.click().run()
    assert not at.exception
    assert any("Sincronizado!" in s.value for s in at.success)
    # CA-001 oculto pelo filtro não foi deletado nem perdido no salvamento
    assert at.session_state["crit_saved_payloads"] == []


def test_execution_tab_long_text_wrapping_and_full_linked_criteria_display() -> None:
    def _run_long_execution():
        from unittest.mock import MagicMock
        import pandas as pd
        from app.ui.tabs.execution import render_execution_tab

        long_crit_desc = (
            "Critério detalhado para validar conciliação completa de pagamentos internacionais sem corte abrupto"
        )
        long_steps = "1. Abrir tela de checkout corporativo com múltiplos parâmetros\n2. Confirmar token longo e validar persistência"
        long_expected = "Sistema exibe confirmação integral com todas as linhas quebradas corretamente"

        df_c = pd.DataFrame(
            [{"ID": "CA-001", "Funcionalidade": "Pagamentos", "Descricao": long_crit_desc, "Tipo": "Func", "Prioridade": "Alta", "Responsavel": "QA", "Status": "OK"}]
        )
        df_t = pd.DataFrame(
            [
                {
                    "ID": "CT-001",
                    "Funcionalidade": "Pagamentos Corporativos",
                    "Titulo": "Execução com título extenso para validar quebra de linha na Execução Rápida",
                    "Passos": long_steps,
                    "Esperado": long_expected,
                    "Status": "Pendente",
                    "Observacao": "",
                }
            ]
        )
        links = [{"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"}]
        render_execution_tab(MagicMock(), exec_id=1, ciclo_ativo="Sprint 1", df_testes=df_t, df_crits=df_c, links=links)

    at = AppTest.from_function(_run_long_execution)
    at.run()
    assert not at.exception
    assert len(at.text) == 0  # st.text substituído por markdown com quebra de linha
    assert any("1. Abrir tela de checkout corporativo" in md.value for md in at.markdown)
    assert any("sem corte abrupto" in cap.value for cap in at.caption)


def test_dashboard_accepts_context_detects_current_and_legacy_renderers() -> None:
    import QaGovernance
    from app.ui.tabs.dashboard import render_dashboard_tab

    def _legacy_renderer(ciclo_ativo, df_testes, df_bugs):
        return None

    def _kwargs_renderer(*args, **kwargs):
        return None

    assert QaGovernance._dashboard_accepts_context(render_dashboard_tab)
    assert not QaGovernance._dashboard_accepts_context(_legacy_renderer)
    assert QaGovernance._dashboard_accepts_context(_kwargs_renderer)


def test_dashboard_context_renderer_receives_all_context_without_warning(monkeypatch) -> None:
    import QaGovernance

    df_t = pd.DataFrame([{"ID": "CT-001", "Status": "OK"}])
    df_b = pd.DataFrame([{"id": 1}])
    df_c = pd.DataFrame([{"ID": "CA-001"}])
    cycles_df = pd.DataFrame([{"id": 1, "titulo": "Sprint 1"}])
    calls = []

    def _modern_renderer(
        ciclo_ativo,
        df_testes,
        df_bugs,
        *,
        df_crits=None,
        links=None,
        evidences=None,
        cycle_meta=None,
        cycles_df=None,
    ):
        calls.append(
            {
                "args": (ciclo_ativo, df_testes, df_bugs),
                "df_crits": df_crits,
                "links": links,
                "evidences": evidences,
                "cycle_meta": cycle_meta,
                "cycles_df": cycles_df,
            }
        )

    warning_spy = MagicMock()
    monkeypatch.setattr(QaGovernance.st, "warning", warning_spy)
    QaGovernance._render_dashboard(
        _modern_renderer,
        "Sprint 1",
        df_t,
        df_b,
        df_crits=df_c,
        links=[{"crit_id": "CA-001", "test_id": "CT-001"}],
        evidences=[{"id": 7}],
        cycle_meta={"projeto": "Portal"},
        cycles_df=cycles_df,
    )
    assert len(calls) == 1
    assert calls[0]["args"][0] == "Sprint 1"
    assert calls[0]["args"][1] is df_t
    assert calls[0]["args"][2] is df_b
    assert calls[0]["df_crits"] is df_c
    assert calls[0]["links"] == [{"crit_id": "CA-001", "test_id": "CT-001"}]
    assert calls[0]["evidences"] == [{"id": 7}]
    assert calls[0]["cycle_meta"] == {"projeto": "Portal"}
    assert calls[0]["cycles_df"] is cycles_df
    warning_spy.assert_not_called()


def test_dashboard_legacy_renderer_degrades_with_warning_and_keeps_other_tabs() -> None:
    import QaGovernance

    def _run_legacy():
        import pandas as pd
        import streamlit as st

        import QaGovernance

        def _legacy_renderer(ciclo_ativo, df_testes, df_bugs):
            st.write(
                f"Visão básica: {ciclo_ativo}; casos={len(df_testes)}; bugs={len(df_bugs)}"
            )

        tabs = st.tabs(["Dashboard", "Bugs"])
        with tabs[0]:
            QaGovernance._render_dashboard(
                _legacy_renderer,
                "Sprint Legada",
                pd.DataFrame([{"ID": "CT-001"}]),
                pd.DataFrame([{"id": 1}]),
                df_crits=pd.DataFrame([{"ID": "CA-001"}]),
                links=[],
                evidences=[],
                cycle_meta={"projeto": "Portal"},
                cycles_df=pd.DataFrame([{"id": 1}]),
            )
        with tabs[1]:
            st.write("Aba Bugs disponível")

    at = AppTest.from_function(_run_legacy)
    at.run()
    assert not at.exception
    assert any("desatualizado" in warning.value for warning in at.warning)
    assert any("reinicie/reimplante" in warning.value for warning in at.warning)
    assert any("Visão básica: Sprint Legada" in md.value for md in at.markdown)
    assert any("Aba Bugs disponível" in md.value for md in at.markdown)







