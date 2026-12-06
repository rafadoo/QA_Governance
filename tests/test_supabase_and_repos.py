"""Testes unitários para inicialização do Supabase e repositórios com mocks."""

from __future__ import annotations

from unittest.mock import MagicMock

import pandas as pd
import pytest

from app.repositories.auth_repo import authenticate_user
from app.repositories.bugs_repo import create_bug, fetch_bugs, update_bugs
from app.repositories.criteria_repo import save_criteria
from app.repositories.cycles_repo import create_cycle, list_cycles
from app.repositories.evidence_repo import upload_and_link_evidence
from app.repositories.tests_repo import save_tests
from app.services.qa_logic import hash_password
from app.supabase_client import (
    RepositoryError,
    SecretsConfigError,
    SupabaseConnectionError,
    init_supabase_client,
)
from tests.conftest import FakeQueryBuilder


def test_init_supabase_client_error_separation() -> None:
    with pytest.raises(SecretsConfigError, match="SUPABASE_URL"):
        init_supabase_client(secrets_mapping={})

    with pytest.raises(SecretsConfigError, match="vazias"):
        init_supabase_client(secrets_mapping={"SUPABASE_URL": "  ", "SUPABASE_KEY": "k"})

    def broken_factory(_url: str, _key: str):
        raise ConnectionError("network down")

    with pytest.raises(SupabaseConnectionError, match="Falha ao conectar"):
        init_supabase_client(
            secrets_mapping={"SUPABASE_URL": "https://x.supabase.co", "SUPABASE_KEY": "key"},
            client_factory=broken_factory,
        )


def test_authenticate_user_scrypt_and_legacy_rehash(make_fake_supabase) -> None:
    hashed = hash_password("minha-senha")
    builder = FakeQueryBuilder(
        data=[{"id": 5, "nome": "Carlos", "email": "c@qa.com", "senha": hashed, "pode_ver_todos": False}]
    )
    client = make_fake_supabase({"usuarios": builder})

    user = authenticate_user(client, "c@qa.com", "minha-senha")
    assert user == {"id": 5, "nome": "Carlos", "email": "c@qa.com", "pode_ver_todos": False}
    assert all(call[0] != "update" for call in builder.calls)

    legacy_builder = FakeQueryBuilder(
        data=[{"id": 6, "nome": "Bia", "email": "b@qa.com", "senha": "plain", "pode_ver_todos": True}]
    )
    legacy_client = make_fake_supabase({"usuarios": legacy_builder})
    legacy_user = authenticate_user(legacy_client, "b@qa.com", "plain")
    assert legacy_user["id"] == 6
    assert any(call[0] == "update" for call in legacy_builder.calls)


def test_authenticate_user_validation_and_error(make_fake_supabase) -> None:
    client = make_fake_supabase({"usuarios": FakeQueryBuilder(error=RuntimeError("timeout"))})
    with pytest.raises(ValueError):
        authenticate_user(client, "", "123")
    with pytest.raises(RepositoryError, match="autenticar"):
        authenticate_user(client, "a@b.com", "123")


def test_cycles_repo_validation_and_ordering(make_fake_supabase) -> None:
    builder = FakeQueryBuilder(data=[{"id": 1, "titulo": "Sprint 1"}, {"id": 2, "titulo": "Sprint 1"}])
    client = make_fake_supabase({"execucoes": builder})

    df = list_cycles(client, user_id=9, pode_ver_todos=False)
    assert len(df) == 2
    assert ("eq", ("user_id", 9)) in builder.calls
    assert ("order", ("id", False)) in builder.calls

    with pytest.raises(ValueError, match="Título do Novo Ciclo"):
        create_cycle(client, user_id=9, titulo="   ")

    create_cycle(client, user_id=9, titulo="Sprint 2")
    assert any(call[0] == "insert" and call[1]["titulo"] == "Sprint 2" for call in builder.calls)


def test_save_criteria_does_not_delete_when_insert_fails(make_fake_supabase) -> None:
    class FailingInsertBuilder(FakeQueryBuilder):
        def execute(self):
            if any(call[0] == "insert" for call in self.calls):
                raise RuntimeError("DB failure mid-save")
            return super().execute()

    builder = FailingInsertBuilder(
        data=[{"crit_id": "CA-001", "funcionalidade": "Auth", "descricao": "Ok", "tipo": "", "prioridade": "Alta", "responsavel": "", "status": "OK"}]
    )
    client = make_fake_supabase({"criterios": builder})

    df_edited = pd.DataFrame(
        [
            {"ID": "CA-002", "Funcionalidade": "Novo", "Descricao": float("nan"), "Tipo": "", "Prioridade": "Media", "Responsavel": "", "Status": "Pendente"}
        ]
    )
    with pytest.raises(RepositoryError, match="salvar critérios"):
        save_criteria(client, exec_id=1, df_edited=df_edited)

    # Garante que delete NÃO foi executado antes da falha de insert
    assert all(call[0] != "delete" for call in builder.calls)


def test_save_tests_reports_orphaned_evidences(make_fake_supabase) -> None:
    tests_builder = FakeQueryBuilder(
        data=[
            {"test_id": "CT-001", "funcionalidade": "Login", "titulo": "T1", "passos": "", "esperado": "", "status": "OK", "observacao": ""},
            {"test_id": "CT-002", "funcionalidade": "Login", "titulo": "T2", "passos": "", "esperado": "", "status": "OK", "observacao": ""},
        ]
    )
    ev_builder = FakeQueryBuilder(data=[{"test_id": "CT-002"}])
    client = make_fake_supabase({"casos_teste": tests_builder, "evidencias": ev_builder})

    df_edited = pd.DataFrame(
        [{"ID": "CT-001", "Funcionalidade": "Login", "Titulo": "T1", "Passos": "", "Esperado": "", "Status": "OK", "Observacao": ""}]
    )
    orphaned = save_tests(client, exec_id=1, df_edited=df_edited)
    assert orphaned == ["CT-002"]


def test_bugs_repo_nan_integration_and_functionality_update(make_fake_supabase, sample_bugs_df) -> None:
    builder = FakeQueryBuilder(data=sample_bugs_df.to_dict("records"))
    client = make_fake_supabase({"bugs": builder})

    df_loaded = fetch_bugs(client, exec_id=1)
    assert len(df_loaded) == 2

    with pytest.raises(ValueError, match="Título do Bug"):
        create_bug(client, 1, "  ", "Login", "desc", "Web", "Produção", "Alta")

    update_bugs(client, sample_bugs_df)
    updates = [payload for action, payload in builder.calls if action == "update"]
    assert len(updates) == 2
    assert updates[0]["status_integracao"] == "Nao Integrado"
    assert updates[0]["funcionalidade"] == "Pagamentos"
    assert updates[1]["status_integracao"] == "Integrado"


def test_upload_and_link_evidence_sanitizes_and_handles_errors() -> None:
    bucket = MagicMock()
    bucket.get_public_url.return_value = "https://cdn.example.com/1/CT-001_foto_1.png"
    ev_builder = FakeQueryBuilder()
    client = MagicMock()
    client.storage.from_.return_value = bucket
    client.table.return_value = ev_builder

    url = upload_and_link_evidence(
        client=client,
        exec_id=1,
        test_id="CT-001",
        filename="foto 1 (ç).PNG",
        content=b"pngbytes",
        content_type="image/png",
    )
    assert url.endswith(".png")
    bucket.upload.assert_called_once_with(
        "1/CT-001_foto_1_c.png",
        b"pngbytes",
        {"upsert": "true", "content-type": "image/png"},
    )

    with pytest.raises(ValueError):
        upload_and_link_evidence(client, 1, "", "a.png", b"data")

    bucket.upload.side_effect = RuntimeError("storage unavailable")
    with pytest.raises(RepositoryError, match="evidência"):
        upload_and_link_evidence(client, 1, "CT-001", "a.png", b"data")
