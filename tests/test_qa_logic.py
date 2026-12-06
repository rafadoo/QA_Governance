"""Testes unitários para regras de negócio puras e sanitização em app/services/qa_logic.py."""

from __future__ import annotations

import pandas as pd
import pytest

from app.config import CORES_GRAF, STATUS_OPCOES
from app.services.qa_logic import (
    compute_integration_status,
    compute_next_auto_id,
    diff_records_by_key,
    hash_password,
    is_blank,
    sanitize_criteria_rows,
    sanitize_filename,
    sanitize_test_rows,
    sanitize_user_session,
    validate_non_empty,
    verify_password,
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
