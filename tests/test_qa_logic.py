"""Testes unitários para regras de negócio puras e sanitização em app/services/qa_logic.py."""

from __future__ import annotations

import io
import json

import pandas as pd
from PIL import Image
import pytest

from app.config import CORES_GRAF, STATUS_OPCOES
from app.services.importers import parse_import_file
from app.services.media_validation import validate_evidence_image
from app.services.qa_logic import (
    build_cloned_criteria_rows,
    build_cloned_test_rows,
    build_criteria_coverage_df,
    build_cycle_pdf_filename,
    build_module_health_df,
    compute_criteria_coverage_status,
    compute_cycle_health_summary,
    compute_integration_status,
    compute_next_auto_id,
    diff_link_targets,
    diff_records_by_key,
    filter_criteria_df,
    filter_tests_df,
    filter_unlinked_criteria,
    hash_password,
    is_blank,
    merge_filtered_criteria_edits,
    merge_filtered_test_edits,
    sanitize_criteria_rows,
    sanitize_filename,
    sanitize_test_rows,
    sanitize_user_session,
    soft_wrap_long_tokens,
    suggest_criterion_defaults,
    suggest_test_defaults,
    validate_non_empty,
    verify_password,
    wrap_label,
)


def test_cores_graf_covers_all_status_options() -> None:
    assert set(STATUS_OPCOES).issubset(set(CORES_GRAF.keys()))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, True),
        (float("nan"), True),
        (pd.NA, True),
        ("", True),
        ("   \t\n ", True),
        ("JIRA-42", False),
        (0, False),
    ],
)
def test_is_blank(value, expected: bool) -> None:
    assert is_blank(value) is expected


@pytest.mark.parametrize(
    ("prefix", "existing", "expected"),
    [
        ("CA", [], "CA-001"),
        ("CA", ["CA-001", "CA-004"], "CA-005"),
        ("CT", ["CT-002", "INVALID", None, float("nan"), "CT-abc"], "CT-003"),
        ("CT", ["CT-010", "CT-002"], "CT-011"),
    ],
)
def test_compute_next_auto_id(prefix: str, existing: list, expected: str) -> None:
    assert compute_next_auto_id(prefix, existing) == expected


@pytest.mark.parametrize(
    ("external_id", "expected"),
    [
        (None, "Nao Integrado"),
        (float("nan"), "Nao Integrado"),
        ("", "Nao Integrado"),
        ("   ", "Nao Integrado"),
        ("JIRA-123", "Integrado"),
        (" AB#99 ", "Integrado"),
    ],
)
def test_compute_integration_status(external_id, expected: str) -> None:
    assert compute_integration_status(external_id) == expected


def test_sanitize_filename_removes_traversal_and_accents() -> None:
    assert sanitize_filename("../../evidência tela 01!.PNG") == "evidencia_tela_01.png"
    assert sanitize_filename("   ") == "evidencia"


def test_validate_non_empty_raises_on_blank() -> None:
    with pytest.raises(ValueError, match="Título"):
        validate_non_empty("   ", "Título")
    assert validate_non_empty("  Sprint 12  ", "Título") == "Sprint 12"


def test_sanitize_criteria_rows_handles_nan_and_validates_ids() -> None:
    df = pd.DataFrame(
        [
            {
                "ID": "CA-001",
                "Funcionalidade": float("nan"),
                "Descricao": None,
                "Tipo": "Funcional",
                "Prioridade": float("nan"),
                "Responsavel": None,
                "Status": float("nan"),
            }
        ]
    )
    rows = sanitize_criteria_rows(df, exec_id=7)
    assert rows == [
        {
            "exec_id": 7,
            "crit_id": "CA-001",
            "funcionalidade": "",
            "descricao": "",
            "tipo": "Funcional",
            "prioridade": "",
            "responsavel": "",
            "status": "Pendente",
        }
    ]

    dup_df = pd.DataFrame([{"ID": "CA-001"}, {"ID": "CA-001"}])
    with pytest.raises(ValueError, match="duplicado"):
        sanitize_criteria_rows(dup_df, exec_id=7)

    blank_df = pd.DataFrame([{"ID": float("nan")}])
    with pytest.raises(ValueError, match="vazio"):
        sanitize_test_rows(blank_df, exec_id=7)


def test_diff_records_by_key() -> None:
    existing = [
        {"exec_id": 1, "crit_id": "CA-001", "status": "Pendente"},
        {"exec_id": 1, "crit_id": "CA-002", "status": "OK"},
        {"exec_id": 1, "crit_id": "CA-003", "status": "Falha"},
    ]
    target = [
        {"exec_id": 1, "crit_id": "CA-001", "status": "OK"},
        {"exec_id": 1, "crit_id": "CA-002", "status": "OK"},
        {"exec_id": 1, "crit_id": "CA-004", "status": "Pendente"},
    ]
    to_insert, to_update, keys_to_delete = diff_records_by_key(existing, target, "crit_id")
    assert to_insert == [{"exec_id": 1, "crit_id": "CA-004", "status": "Pendente"}]
    assert to_update == [{"exec_id": 1, "crit_id": "CA-001", "status": "OK"}]
    assert keys_to_delete == ["CA-003"]


def test_password_hashing_and_session_sanitization() -> None:
    hashed = hash_password("segredo123")
    assert hashed.startswith("scrypt$")
    assert verify_password("segredo123", hashed) == (True, False)
    assert verify_password("errada", hashed) == (False, False)
    assert verify_password("legado", "legado") == (True, True)
    assert verify_password("errado", "legado") == (False, False)

    session_user = sanitize_user_session(
        {"id": 1, "nome": "Ana", "email": "ana@corp.com", "senha": "secret", "pode_ver_todos": 1}
    )
    assert "senha" not in session_user
    assert session_user == {
        "id": 1,
        "nome": "Ana",
        "email": "ana@corp.com",
        "pode_ver_todos": True,
    }


def _make_image_bytes(fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (12, 12), color=(44, 62, 80)).save(buf, format=fmt)
    return buf.getvalue()


def test_media_validation_accepts_valid_png_and_jpeg() -> None:
    png_bytes = _make_image_bytes("PNG")
    jpeg_bytes = _make_image_bytes("JPEG")

    assert validate_evidence_image("tela.png", png_bytes, "image/png") == "image/png"
    assert validate_evidence_image("foto.jpg", jpeg_bytes, "image/jpg") == "image/jpeg"
    assert validate_evidence_image("foto.jpeg", jpeg_bytes, None) == "image/jpeg"


def test_media_validation_rejects_fake_corrupted_oversized_or_mismatched_files() -> None:
    png_bytes = _make_image_bytes("PNG")

    with pytest.raises(ValueError, match="vazio"):
        validate_evidence_image("vazio.png", b"", "image/png")

    with pytest.raises(ValueError, match="limite"):
        validate_evidence_image("grande.png", png_bytes, "image/png", max_bytes=10)

    with pytest.raises(ValueError, match="Extensão"):
        validate_evidence_image("script.svg", png_bytes, "image/svg+xml")

    with pytest.raises(ValueError, match="MIME type"):
        validate_evidence_image("tela.png", png_bytes, "application/pdf")

    with pytest.raises(ValueError, match="inválido"):
        validate_evidence_image("falso.png", b"<html>not an image</html>", "image/png")

    with pytest.raises(ValueError, match="corrompido"):
        validate_evidence_image("quebrado.png", b"\x89PNG\r\n\x1a\ncorrupted", "image/png")

    with pytest.raises(ValueError, match="diverge"):
        validate_evidence_image("tela.png", png_bytes, "image/jpeg")

    with pytest.raises(ValueError, match="Extensão"):
        validate_evidence_image("tela.jpg", png_bytes, "image/png")


def test_suggest_defaults_and_templates_handle_empty_nan_and_history() -> None:
    empty_defaults = suggest_criterion_defaults(pd.DataFrame())
    assert empty_defaults["Prioridade"] == "Media"
    assert empty_defaults["Tipo"] == "Funcional"

    hist_crits = pd.DataFrame(
        [
            {"Funcionalidade": "Auth", "Tipo": "Segurança", "Prioridade": "Alta", "Responsavel": "Ana"},
            {"Funcionalidade": float("nan"), "Tipo": None, "Prioridade": "Invalida", "Responsavel": "   "},
        ]
    )
    custom_crit = suggest_criterion_defaults(hist_crits)
    assert custom_crit["Funcionalidade"] == "Auth"
    assert custom_crit["Tipo"] == "Segurança"
    assert custom_crit["Prioridade"] == "Alta"
    assert custom_crit["Responsavel"] == "Ana"

    tpl_crit = suggest_criterion_defaults(hist_crits, "Fluxo de Autenticação / Permissão")
    assert "autenticados" in tpl_crit["Descricao"]
    assert tpl_crit["Prioridade"] == "Alta"

    hist_tests = pd.DataFrame([{"Funcionalidade": "Pagamentos"}, {"Funcionalidade": float("nan")}])
    custom_test = suggest_test_defaults(hist_tests)
    assert custom_test["Funcionalidade"] == "Pagamentos"

    tpl_test = suggest_test_defaults(hist_tests, "Login / Acesso com Sucesso")
    assert tpl_test["Funcionalidade"] == "Autenticação"
    assert "Validar login" in tpl_test["Titulo"]


def test_build_cloned_rows_sequential_ids_and_reset_policy() -> None:
    source_tests = [
        {
            "test_id": "CT-001",
            "funcionalidade": "Login",
            "titulo": "Acesso válido",
            "passos": "1. Logar",
            "esperado": "Painel",
            "status": "Falha",
            "observacao": "Erro 500",
        },
        {
            "test_id": "CT-002",
            "funcionalidade": "Logout",
            "titulo": "Sair",
            "passos": "1. Sair",
            "esperado": "Tela login",
            "status": "OK",
            "observacao": "Passou",
        },
    ]

    cloned_reset = build_cloned_test_rows(source_tests, dest_exec_id=9, existing_dest_ids=["CT-004"], reset_execution=True)
    assert [r["test_id"] for r in cloned_reset] == ["CT-005", "CT-006"]
    assert all(r["exec_id"] == 9 and r["status"] == "Pendente" and r["observacao"] == "" for r in cloned_reset)

    cloned_keep = build_cloned_test_rows(source_tests, dest_exec_id=9, existing_dest_ids=[], reset_execution=False)
    assert [r["test_id"] for r in cloned_keep] == ["CT-001", "CT-002"]
    assert cloned_keep[0]["status"] == "Falha"
    assert cloned_keep[0]["observacao"] == "Erro 500"

    cloned_crits = build_cloned_criteria_rows(
        [{"crit_id": "CA-001", "funcionalidade": "Auth", "descricao": "Desc", "tipo": "Func", "prioridade": "Alta", "responsavel": "QA", "status": "OK"}],
        dest_exec_id=9,
        reset_execution=True,
    )
    assert cloned_crits[0]["status"] == "Pendente"
    assert cloned_crits[0]["exec_id"] == 9


def test_parse_import_file_csv_json_xlsx_and_duplicate_strategies() -> None:
    csv_bytes = "ID;Modulo;Descrição;Prioridade;Status\nCA-001;Auth;Já existe;Alta;OK\n;Pagamentos;Novo critério;Media;Pendente\n".encode("utf-8")

    res_skip = parse_import_file("lote.csv", csv_bytes, kind="criteria", exec_id=3, existing_ids=["CA-001"], duplicate_strategy="skip")
    assert not res_skip.errors
    assert res_skip.summary == {"to_insert": 1, "to_update": 0, "skipped": 1, "renamed": 0}
    assert res_skip.to_insert[0]["crit_id"] == "CA-002"

    res_overwrite = parse_import_file("lote.csv", csv_bytes, kind="criteria", exec_id=3, existing_ids=["CA-001"], duplicate_strategy="overwrite")
    assert res_overwrite.summary["to_update"] == 1
    assert res_overwrite.to_update[0]["crit_id"] == "CA-001"

    res_rename = parse_import_file("lote.csv", csv_bytes, kind="criteria", exec_id=3, existing_ids=["CA-001"], duplicate_strategy="rename")
    assert res_rename.summary == {"to_insert": 2, "to_update": 0, "skipped": 0, "renamed": 1}
    assert {r["crit_id"] for r in res_rename.to_insert} == {"CA-002", "CA-003"}

    # JSON de casos de teste
    json_bytes = json.dumps(
        {"items": [{"titulo": "Fluxo checkout", "passos": "1. Pagar", "esperado": "Aprovado"}]}
    ).encode("utf-8")
    res_json = parse_import_file("casos.json", json_bytes, kind="tests", exec_id=4, existing_ids=["CT-009"])
    assert not res_json.errors
    assert res_json.to_insert[0]["test_id"] == "CT-010"
    assert res_json.to_insert[0]["status"] == "Pendente"

    # XLSX de casos de teste
    xlsx_buf = io.BytesIO()
    pd.DataFrame([{"Titulo": "Via Excel", "Funcionalidade": "Relatórios"}]).to_excel(xlsx_buf, index=False)
    res_xlsx = parse_import_file("casos.xlsx", xlsx_buf.getvalue(), kind="tests", exec_id=4)
    assert not res_xlsx.errors
    assert res_xlsx.to_insert[0]["test_id"] == "CT-001"
    assert res_xlsx.to_insert[0]["titulo"] == "Via Excel"

    # Valida erros de formato, colunas ausentes e linhas inválidas
    bad_csv = "Titulo;Status\n;OK\nCaso 2;StatusInvalido\n".encode("utf-8")
    res_bad = parse_import_file("ruins.csv", bad_csv, kind="tests", exec_id=4)
    assert len(res_bad.errors) == 2

    res_ext = parse_import_file("lote.txt", b"abc", kind="tests", exec_id=4)
    assert "Formato não suportado" in res_ext.errors[0]


def test_filter_tests_df_and_merge_filtered_test_edits() -> None:
    df_all = pd.DataFrame(
        [
            {"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "Login OK", "Passos": "1", "Esperado": "Painel", "Status": "OK", "Observacao": ""},
            {"ID": "CT-002", "Funcionalidade": "Pagamentos", "Titulo": "Checkout", "Passos": "1", "Esperado": "Pago", "Status": "Falha", "Observacao": "Erro 500"},
            {"ID": "CT-003", "Funcionalidade": "Auth", "Titulo": "Logout", "Passos": "1", "Esperado": "Login", "Status": "Pendente", "Observacao": float("nan")},
        ]
    )

    f_mod = filter_tests_df(df_all, modulo="Auth")
    assert f_mod["ID"].tolist() == ["CT-001", "CT-003"]

    f_status = filter_tests_df(df_all, status="Falha")
    assert f_status["ID"].tolist() == ["CT-002"]

    f_text = filter_tests_df(df_all, search_text="erro 500")
    assert f_text["ID"].tolist() == ["CT-002"]

    # Edita somente o conjunto filtrado (CT-001 e CT-003) sem apagar CT-002 oculto
    edited_subset = f_mod.copy()
    edited_subset.loc[edited_subset["ID"] == "CT-003", "Status"] = "OK"
    edited_subset = pd.concat(
        [
            edited_subset,
            pd.DataFrame(
                [{"ID": "CT-004", "Funcionalidade": "Auth", "Titulo": "Novo", "Passos": "", "Esperado": "", "Status": "Pendente", "Observacao": ""}]
            ),
        ],
        ignore_index=True,
    )

    merged = merge_filtered_test_edits(df_all, edited_subset, visible_ids=["CT-001", "CT-003"])
    assert merged["ID"].tolist() == ["CT-001", "CT-002", "CT-003", "CT-004"]
    assert merged.loc[merged["ID"] == "CT-002", "Status"].iloc[0] == "Falha"
    assert merged.loc[merged["ID"] == "CT-003", "Status"].iloc[0] == "OK"

    # Colisão com ID oculto pelo filtro deve falhar explicitamente
    colliding = edited_subset.copy()
    colliding.loc[colliding["ID"] == "CT-004", "ID"] = "CT-002"
    with pytest.raises(ValueError, match="oculto pelo filtro"):
        merge_filtered_test_edits(df_all, colliding, visible_ids=["CT-001", "CT-003"])


def test_traceability_coverage_and_unlinked_filters() -> None:
    df_crits = pd.DataFrame(
        [
            {"ID": "CA-001", "Funcionalidade": "Auth", "Descricao": "Login", "Tipo": "Func", "Prioridade": "Alta", "Responsavel": "QA", "Status": "OK"},
            {"ID": "CA-002", "Funcionalidade": "Pagamentos", "Descricao": "Pix", "Tipo": "Func", "Prioridade": "Alta", "Responsavel": "QA", "Status": "Pendente"},
            {"ID": "CA-003", "Funcionalidade": "Relatórios", "Descricao": "PDF", "Tipo": "Func", "Prioridade": "Media", "Responsavel": "QA", "Status": "OK"},
        ]
    )
    df_tests = pd.DataFrame(
        [
            {"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "T1", "Passos": "", "Esperado": "", "Status": "OK", "Observacao": ""},
            {"ID": "CT-002", "Funcionalidade": "Auth", "Titulo": "T2", "Passos": "", "Esperado": "", "Status": "Falha", "Observacao": ""},
            {"ID": "CT-003", "Funcionalidade": "Relatórios", "Titulo": "T3", "Passos": "", "Esperado": "", "Status": "N/A", "Observacao": ""},
            {"ID": "CT-004", "Funcionalidade": "Extra", "Titulo": "Órfão", "Passos": "", "Esperado": "", "Status": "Pendente", "Observacao": ""},
        ]
    )
    links = [
        {"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"},
        {"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-002"},
        {"exec_id": 1, "crit_id": "CA-003", "test_id": "CT-003"},
    ]

    cov = build_criteria_coverage_df(df_crits, df_tests, links)
    assert cov.set_index("ID")["Qtd_Casos"].to_dict() == {"CA-001": 2, "CA-002": 0, "CA-003": 1}
    assert cov.set_index("ID")["Status_Cobertura"].to_dict() == {
        "CA-001": "Falha",
        "CA-002": "Sem Vínculo",
        "CA-003": "N/A",
    }
    assert cov.set_index("ID")["Casos_Vinculados"].to_dict()["CA-001"] == "CT-001, CT-002"

    assert compute_criteria_coverage_status([]) == "Sem Vínculo"
    assert compute_criteria_coverage_status(["OK", "Bloqueado"]) == "Bloqueado"
    assert compute_criteria_coverage_status(["OK", "N/A"]) == "OK"

    unlinked_crits = filter_unlinked_criteria(df_crits, links)
    assert unlinked_crits["ID"].tolist() == ["CA-002"]

    unlinked_tests = filter_tests_df(df_tests, only_unlinked=True, linked_test_ids=["CT-001", "CT-002", "CT-003"])
    assert unlinked_tests["ID"].tolist() == ["CT-004"]

    to_add, to_remove = diff_link_targets(["CA-001", "CA-002"], ["CA-002", "CA-003", "CA-003"])
    assert to_add == ["CA-003"]
    assert to_remove == ["CA-001"]


def test_wrap_label_soft_wrap_and_pdf_filename() -> None:
    assert wrap_label(float("nan")) == "Sem Módulo"
    wrapped = wrap_label("Gestão Financeira / Conciliação Bancária Automática", max_line_len=18, max_lines=2)
    assert "<br>" in wrapped
    assert wrapped.endswith("…")

    long_token = "https://exemplo.interno.empresa.com.br/api/v2/recurso_extremamente_longo_para_teste_pdf"
    soft = soft_wrap_long_tokens(f"URL: {long_token}\nFim", max_token_len=20)
    assert "\nFim" in soft
    assert all(len(part) <= 20 for part in soft.split())

    fname = build_cycle_pdf_filename("Projeto 🚀 / Sprint 99 — " + ("X" * 90))
    assert fname.startswith("QA_")
    assert fname.endswith(".pdf")
    assert len(fname) <= 67


def test_filter_criteria_and_merge_edits() -> None:
    df_crits = pd.DataFrame(
        [
            {"ID": "CA-001", "Funcionalidade": "Auth", "Descricao": "Login com MFA", "Tipo": "Segurança", "Prioridade": "Alta", "Responsavel": "Ana", "Status": "OK"},
            {"ID": "CA-002", "Funcionalidade": "Pix", "Descricao": "Transferência instantânea", "Tipo": "Funcional", "Prioridade": "Critica", "Responsavel": "Leo", "Status": "Pendente"},
        ]
    )
    filtered = filter_criteria_df(
        df_crits,
        modulo="Pix",
        prioridade="Critica",
        search_text="instantânea",
        only_unlinked=True,
        linked_crit_ids=["CA-001"],
    )
    assert filtered["ID"].tolist() == ["CA-002"]

    edited = filtered.copy()
    edited.loc[0, "Status"] = "OK"
    merged = merge_filtered_criteria_edits(df_crits, edited, visible_ids=["CA-002"])
    assert merged["ID"].tolist() == ["CA-001", "CA-002"]
    assert merged.loc[merged["ID"] == "CA-002", "Status"].iloc[0] == "OK"


def test_compute_cycle_health_summary_and_module_health() -> None:
    empty_summary = compute_cycle_health_summary(pd.DataFrame())
    assert empty_summary["readiness_label"] == "Sem Casos de Teste"
    assert empty_summary["readiness_level"] == "info"

    df_tests = pd.DataFrame(
        [
            {"ID": "CT-001", "Funcionalidade": "Auth", "Titulo": "T1", "Status": "OK"},
            {"ID": "CT-002", "Funcionalidade": "Auth", "Titulo": "T2", "Status": "N/A"},
            {"ID": "CT-003", "Funcionalidade": "", "Titulo": "T3", "Status": "Falha"},
        ]
    )
    df_crits = pd.DataFrame(
        [
            {"ID": "CA-001", "Funcionalidade": "Auth", "Descricao": "Login"},
            {"ID": "CA-002", "Funcionalidade": "Pagamentos", "Descricao": "Checkout"},
        ]
    )
    links = [{"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"}]
    df_bugs = pd.DataFrame(
        [
            {"id": 1, "funcionalidade": "Auth", "prioridade": "Critica", "status": "Novo", "status_integracao": "Nao Integrado"},
            {"id": 2, "funcionalidade": "Pagamentos", "prioridade": "Baixa", "status": "Validado", "status_integracao": "Integrado"},
        ]
    )

    summary = compute_cycle_health_summary(df_tests, df_crits, links, df_bugs)
    assert summary["total_tests"] == 3
    assert summary["applicable_tests"] == 2
    assert summary["executed_tests"] == 2
    assert summary["execution_rate"] == 100.0
    assert summary["pass_rate"] == 50.0
    assert summary["coverage_rate"] == 50.0
    assert summary["open_bugs"] == 1
    assert summary["critical_open_bugs"] == 1
    assert summary["readiness_label"] == "Com Bloqueios / Atenção"

    mod_df = build_module_health_df(df_tests, df_crits, links, df_bugs)
    assert mod_df["Modulo"].tolist()[0] == "Sem Módulo"
    assert "Auth" in mod_df["Modulo"].tolist()
    assert mod_df.loc[mod_df["Modulo"] == "Auth", "Situacao"].iloc[0] == "Crítico"

    ready_summary = compute_cycle_health_summary(
        pd.DataFrame([{"ID": "CT-001", "Funcionalidade": "Auth", "Status": "OK"}]),
        pd.DataFrame([{"ID": "CA-001", "Funcionalidade": "Auth", "Descricao": "Ok"}]),
        [{"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"}],
        pd.DataFrame(),
    )
    assert ready_summary["readiness_label"] == "Apto para Liberação"
    assert ready_summary["readiness_level"] == "success"
