"""Testes unitários para inicialização do Supabase e repositórios com mocks."""

from __future__ import annotations

import io
from unittest.mock import MagicMock

import pandas as pd
from PIL import Image
import pytest

from app.repositories.auth_repo import authenticate_user
from app.repositories.bugs_repo import create_bug, fetch_bugs, update_bugs
from app.repositories.criteria_repo import create_criterion, import_criteria_batch, save_criteria
from app.repositories.cycles_repo import clone_cycle, create_cycle, list_cycles, update_cycle
from app.repositories.evidence_repo import (
    fetch_evidence_image_bytes,
    fetch_evidences,
    upload_and_link_evidence,
)
from app.repositories.links_repo import fetch_links, sync_links_for_criterion, sync_links_for_test
from app.repositories.tests_repo import (
    clone_tests,
    create_test,
    import_tests_batch,
    save_tests,
    update_test_execution,
)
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


def test_cycles_repo_validation_ordering_metadata_and_fallback(make_fake_supabase) -> None:
    builder = FakeQueryBuilder(
        data=[
            {"id": 1, "titulo": "Sprint Antiga", "status_ciclo": "Arquivado"},
            {"id": 2, "titulo": "Sprint 1", "status_ciclo": "Em Andamento"},
            {"id": 3, "titulo": "Sprint 2", "status_ciclo": "Planejamento"},
        ]
    )
    client = make_fake_supabase({"execucoes": builder})

    df = list_cycles(client, user_id=9, pode_ver_todos=False)
    assert len(df) == 3
    assert ("eq", ("user_id", 9)) in builder.calls
    assert ("order", ("id", True)) in builder.calls
    # Ciclos ativos mais recentes primeiro, arquivados depois
    assert df["id"].tolist() == [3, 2, 1]
    assert list(df.columns) >= ["id", "titulo", "projeto", "status_ciclo", "descricao"]

    with pytest.raises(ValueError, match="Título do Novo Ciclo"):
        create_cycle(client, user_id=9, titulo="   ")

    used_full = create_cycle(
        client,
        user_id=9,
        titulo="Sprint 3",
        projeto="Portal B2B",
        status_ciclo="Planejamento",
        descricao="Escopo inicial",
    )
    assert used_full is True
    assert any(
        call[0] == "insert"
        and call[1]["titulo"] == "Sprint 3"
        and call[1]["projeto"] == "Portal B2B"
        and call[1]["status_ciclo"] == "Planejamento"
        for call in builder.calls
    )

    updated_full = update_cycle(
        client,
        exec_id=2,
        titulo="Sprint 1 - Revisada",
        projeto="Portal B2B",
        status_ciclo="Concluído",
        descricao="Finalizada",
    )
    assert updated_full is True
    assert any(
        call[0] == "update" and call[1]["status_ciclo"] == "Concluído"
        for call in builder.calls
    )

    # Fallback quando colunas opcionais ainda não existem no banco
    class MissingMetadataColumnBuilder(FakeQueryBuilder):
        def execute(self):
            write_calls = [
                payload
                for action, payload in self.calls
                if action in {"insert", "update"} and isinstance(payload, dict)
            ]
            if write_calls and "status_ciclo" in write_calls[-1]:
                raise RuntimeError("PGRST204: Could not find the 'status_ciclo' column of 'execucoes'")
            return super().execute()

    fallback_builder = MissingMetadataColumnBuilder()
    fallback_client = make_fake_supabase({"execucoes": fallback_builder})
    assert create_cycle(fallback_client, user_id=9, titulo="Sprint Fallback", projeto="App") is False
    assert update_cycle(fallback_client, exec_id=1, titulo="Sprint Renomeada", status_ciclo="Arquivado") is False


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


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (12, 12), color=(75, 76, 106)).save(buf, format="PNG")
    return buf.getvalue()


def test_upload_and_link_evidence_sanitizes_and_handles_errors() -> None:
    png_bytes = _make_png_bytes()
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
        content=png_bytes,
        content_type="image/png",
    )
    assert url.endswith(".png")
    bucket.upload.assert_called_once_with(
        "1/CT-001_foto_1_c.png",
        png_bytes,
        {"upsert": "true", "content-type": "image/png"},
    )

    bucket.upload.reset_mock()
    with pytest.raises(ValueError):
        upload_and_link_evidence(client, 1, "", "a.png", png_bytes)

    # Arquivo falso/corrompido deve falhar antes de chamar o Storage
    with pytest.raises(ValueError, match="inválido"):
        upload_and_link_evidence(client, 1, "CT-001", "falso.png", b"not-a-png", "image/png")
    bucket.upload.assert_not_called()

    bucket.upload.side_effect = RuntimeError("storage unavailable")
    with pytest.raises(RepositoryError, match="evidência"):
        upload_and_link_evidence(client, 1, "CT-001", "a.png", png_bytes)


def test_create_criterion_and_test_with_template_payload(make_fake_supabase) -> None:
    crit_builder = FakeQueryBuilder(data=[{"crit_id": "CA-003"}])
    test_builder = FakeQueryBuilder(data=[{"test_id": "CT-007"}])
    client = make_fake_supabase({"criterios": crit_builder, "casos_teste": test_builder})

    with pytest.raises(ValueError, match="Descrição"):
        create_criterion(client, 1, descricao="   ", require_description=True)

    new_ca = create_criterion(
        client,
        1,
        funcionalidade="Auth",
        descricao="Validar token",
        tipo="Segurança",
        prioridade="Alta",
        responsavel="QA",
        require_description=True,
    )
    assert new_ca == "CA-004"
    assert any(
        action == "insert" and payload["crit_id"] == "CA-004" and payload["descricao"] == "Validar token"
        for action, payload in crit_builder.calls
    )

    with pytest.raises(ValueError, match="Título"):
        create_test(client, 1, titulo="", require_title=True)

    new_ct = create_test(
        client,
        1,
        funcionalidade="Auth",
        titulo="Login válido",
        passos="1. Entrar",
        esperado="Sucesso",
        require_title=True,
    )
    assert new_ct == "CT-008"
    assert any(
        action == "insert" and payload["test_id"] == "CT-008" and payload["titulo"] == "Login válido"
        for action, payload in test_builder.calls
    )


def test_clone_tests_and_clone_cycle_with_compensation(make_fake_supabase) -> None:
    source_tests_builder = FakeQueryBuilder(
        data=[
            {
                "test_id": "CT-001",
                "funcionalidade": "Login",
                "titulo": "Acesso",
                "passos": "1. Entrar",
                "esperado": "OK",
                "status": "Falha",
                "observacao": "Bug",
            }
        ]
    )
    client_tests = make_fake_supabase({"casos_teste": source_tests_builder})
    with pytest.raises(ValueError, match="ao menos um"):
        clone_tests(client_tests, 1, [])

    created_ids = clone_tests(client_tests, source_exec_id=1, test_ids=["CT-001"], dest_exec_id=2, reset_execution=True)
    assert created_ids == ["CT-002"]
    inserted_batch = next(payload for action, payload in source_tests_builder.calls if action == "insert")
    assert inserted_batch[0]["exec_id"] == 2
    assert inserted_batch[0]["status"] == "Pendente"
    assert inserted_batch[0]["observacao"] == ""

    # Clone de ciclo completo com vínculos N:N e sem copiar evidências
    exec_builder = FakeQueryBuilder(data=[{"id": 99, "titulo": "Sprint Clonada", "projeto": "Core"}])
    crit_builder = FakeQueryBuilder(
        data=[{"crit_id": "CA-001", "funcionalidade": "Auth", "descricao": "Desc", "tipo": "Func", "prioridade": "Alta", "responsavel": "QA", "status": "OK"}]
    )
    test_builder = FakeQueryBuilder(
        data=[{"test_id": "CT-001", "funcionalidade": "Auth", "titulo": "Login", "passos": "", "esperado": "", "status": "OK", "observacao": "Ok"}]
    )
    links_builder = FakeQueryBuilder(
        data=[{"crit_id": "CA-001", "test_id": "CT-001"}]
    )
    ev_builder = FakeQueryBuilder()
    cycle_client = make_fake_supabase(
        {
            "execucoes": exec_builder,
            "criterios": crit_builder,
            "casos_teste": test_builder,
            "criterio_caso_vinculos": links_builder,
            "evidencias": ev_builder,
        }
    )
    new_exec_id, counts = clone_cycle(cycle_client, user_id=7, source_exec_id=1, new_title="Sprint Clonada", reset_execution=True)
    assert new_exec_id == 99
    assert counts == {"criterios": 1, "casos_teste": 1, "vinculos": 1}
    assert any(
        action == "insert" and payload == [{"exec_id": 99, "crit_id": "CA-001", "test_id": "CT-001"}]
        for action, payload in links_builder.calls
    )
    assert ev_builder.calls == []

    # Compensação caso a cópia de filhos falhe
    class FailingTestInsertBuilder(FakeQueryBuilder):
        def execute(self):
            if any(action == "insert" for action, _ in self.calls):
                raise RuntimeError("Insert tests failed")
            return super().execute()

    exec_comp_builder = FakeQueryBuilder(data=[{"id": 100}])
    crit_comp_builder = FakeQueryBuilder(data=[])
    fail_test_builder = FailingTestInsertBuilder(
        data=[{"test_id": "CT-001", "funcionalidade": "Auth", "titulo": "Login", "passos": "", "esperado": "", "status": "OK", "observacao": ""}]
    )
    comp_client = make_fake_supabase(
        {"execucoes": exec_comp_builder, "criterios": crit_comp_builder, "casos_teste": fail_test_builder}
    )
    with pytest.raises(RepositoryError, match="clonar o ciclo"):
        clone_cycle(comp_client, user_id=7, source_exec_id=1, new_title="Sprint Falha")
    assert any(action == "delete" for action, _ in exec_comp_builder.calls)


def test_import_batches_insert_and_update_without_delete(make_fake_supabase) -> None:
    crit_builder = FakeQueryBuilder()
    test_builder = FakeQueryBuilder()
    client = make_fake_supabase({"criterios": crit_builder, "casos_teste": test_builder})

    crit_counts = import_criteria_batch(
        client,
        exec_id=1,
        to_insert=[{"exec_id": 1, "crit_id": "CA-002", "descricao": "Nova"}],
        to_update=[{"exec_id": 1, "crit_id": "CA-001", "descricao": "Atualizada"}],
    )
    assert crit_counts == {"inserted": 1, "updated": 1}
    assert all(action != "delete" for action, _ in crit_builder.calls)
    assert any(action == "update" and payload["descricao"] == "Atualizada" for action, payload in crit_builder.calls)
    assert any(action == "insert" and payload[0]["crit_id"] == "CA-002" for action, payload in crit_builder.calls)

    test_counts = import_tests_batch(
        client,
        exec_id=1,
        to_insert=[{"exec_id": 1, "test_id": "CT-003", "titulo": "Novo"}],
        to_update=[],
    )
    assert test_counts == {"inserted": 1, "updated": 0}
    assert all(action != "delete" for action, _ in test_builder.calls)


def test_update_test_execution_updates_single_row_without_deletes(make_fake_supabase) -> None:
    test_builder = FakeQueryBuilder()
    client = make_fake_supabase({"casos_teste": test_builder})

    with pytest.raises(ValueError, match="ID do Teste"):
        update_test_execution(client, exec_id=1, test_id="  ", status="OK")

    with pytest.raises(ValueError, match="Status inválido"):
        update_test_execution(client, exec_id=1, test_id="CT-001", status="Invalido")

    update_test_execution(client, exec_id=5, test_id="CT-002", status="Falha", observacao="Erro HTTP 500")
    assert all(action != "delete" for action, _ in test_builder.calls)
    assert ("update", {"status": "Falha", "observacao": "Erro HTTP 500"}) in test_builder.calls
    assert ("eq", ("exec_id", 5)) in test_builder.calls
    assert ("eq", ("test_id", "CT-002")) in test_builder.calls


def test_links_repo_fetch_sync_idempotency_and_missing_table_error(make_fake_supabase) -> None:
    links_builder = FakeQueryBuilder(
        data=[
            {"exec_id": 1, "crit_id": "CA-001", "test_id": "CT-001"},
            {"exec_id": 1, "crit_id": "CA-002", "test_id": "CT-001"},
        ]
    )
    client = make_fake_supabase({"criterio_caso_vinculos": links_builder})

    rows = fetch_links(client, exec_id=1)
    assert len(rows) == 2

    # Sincroniza critérios para CT-001: mantém CA-002, remove CA-001 e adiciona CA-003
    res_test = sync_links_for_test(client, exec_id=1, test_id="CT-001", crit_ids=["CA-002", "CA-003", "CA-003"])
    assert res_test == {"added": 1, "removed": 1}
    assert ("insert", [{"exec_id": 1, "test_id": "CT-001", "crit_id": "CA-003"}]) in links_builder.calls
    assert ("in_", ("crit_id", ["CA-001"])) in links_builder.calls

    # Sincroniza casos para CA-001 quando já igual (idempotente -> nenhuma escrita)
    crit_builder = FakeQueryBuilder(data=[{"test_id": "CT-001"}])
    client_noop = make_fake_supabase({"criterio_caso_vinculos": crit_builder})
    res_crit = sync_links_for_criterion(client_noop, exec_id=1, crit_id="CA-001", test_ids=["CT-001"])
    assert res_crit == {"added": 0, "removed": 0}
    assert all(action not in {"insert", "delete"} for action, _ in crit_builder.calls)

    with pytest.raises(ValueError, match="ID do Critério"):
        sync_links_for_criterion(client_noop, exec_id=1, crit_id=" ", test_ids=[])

    missing_builder = FakeQueryBuilder(error=RuntimeError("PGRST205: Could not find the table 'public.criterio_caso_vinculos'"))
    missing_client = make_fake_supabase({"criterio_caso_vinculos": missing_builder})
    with pytest.raises(RepositoryError, match="migrations/001_criterio_caso_vinculos.sql"):
        fetch_links(missing_client, exec_id=1)


def test_fetch_evidences_and_fetch_evidence_image_bytes(make_fake_supabase) -> None:
    ev_builder = FakeQueryBuilder(
        data=[{"id": 1, "exec_id": 2, "test_id": "CT-001", "caminho": "https://cdn.test/2/CT-001_ok.png", "data": "2026-12-06"}]
    )
    client = make_fake_supabase({"evidencias": ev_builder})
    rows = fetch_evidences(client, exec_id=2)
    assert rows[0]["data"] == "2026-12-06"

    png_bytes = _make_png_bytes()

    def _fake_get(url: str, timeout: int = 10):
        resp = MagicMock()
        if "ok.png" in url:
            resp.content = png_bytes
            resp.headers = {"Content-Type": "image/png"}
            resp.raise_for_status.return_value = None
            return resp
        if "corrupt.png" in url:
            resp.content = b"<html>fake</html>"
            resp.headers = {"Content-Type": "image/png"}
            resp.raise_for_status.return_value = None
            return resp
        resp.raise_for_status.side_effect = RuntimeError("404")
        return resp

    raw, mime = fetch_evidence_image_bytes("https://cdn.test/2/CT-001_ok.png", http_get=_fake_get)
    assert raw == png_bytes
    assert mime == "image/png"

    with pytest.raises(ValueError, match="URL de evidência inválida"):
        fetch_evidence_image_bytes("file:///etc/passwd", http_get=_fake_get)

    with pytest.raises(ValueError, match="inválido"):
        fetch_evidence_image_bytes("https://cdn.test/2/corrupt.png", http_get=_fake_get)

    with pytest.raises(RuntimeError, match="404"):
        fetch_evidence_image_bytes("https://cdn.test/2/missing.png", http_get=_fake_get)
