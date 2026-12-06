"""Shared pytest fixtures for QA Governance tests."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pandas as pd
import pytest


@pytest.fixture
def sample_criterios_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "ID": "CA-001",
                "Funcionalidade": "Login",
                "Descricao": "Validar acesso com credenciais válidas",
                "Tipo": "Funcional",
                "Prioridade": "Alta",
                "Responsavel": "QA",
                "Status": "OK",
            },
            {
                "ID": "CA-002",
                "Funcionalidade": "Sprint Board",
                "Descricao": "Exibir status da sprint",
                "Tipo": "UI",
                "Prioridade": "Media",
                "Responsavel": "Dev",
                "Status": "Pendente",
            },
        ]
    )


@pytest.fixture
def sample_testes_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "ID": "CT-001",
                "Funcionalidade": "Login",
                "Titulo": "Autenticação com sucesso",
                "Passos": "1. Informar e-mail\n2. Informar senha\n3. Clicar em Acessar",
                "Esperado": "Redirecionar para o painel",
                "Status": "OK",
                "Observacao": "",
            },
            {
                "ID": "CT-002",
                "Funcionalidade": "Pagamentos",
                "Titulo": "Checkout com cupom — teste Unicode “aspas”",
                "Passos": "Aplicar cupom válido",
                "Esperado": "Desconto aplicado corretamente",
                "Status": "Falha",
                "Observacao": "Erro 500 intermitente",
            },
        ]
    )


@pytest.fixture
def sample_bugs_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "id": 10,
                "exec_id": 1,
                "titulo": "Erro 500 no checkout",
                "descricao": "Falha ao aplicar cupom",
                "aplicacao": "Web",
                "ambiente": "Homologação",
                "prioridade": "Critica",
                "funcionalidade": "Pagamentos",
                "status": "Novo",
                "id_externo": float("nan"),
                "status_integracao": "Nao Integrado",
            },
            {
                "id": 11,
                "exec_id": 1,
                "titulo": "Botão desalinhado",
                "descricao": "Layout mobile quebrado",
                "aplicacao": "App",
                "ambiente": "Desenvolvimento",
                "prioridade": "Baixa",
                "funcionalidade": "Login",
                "status": "Em Correção",
                "id_externo": "JIRA-123",
                "status_integracao": "Integrado",
            },
        ]
    )


class FakeQueryBuilder:
    """Fluent mock builder mimicking PostgREST table query chains."""

    def __init__(self, data: list[dict[str, Any]] | None = None, error: Exception | None = None):
        self._data = data if data is not None else []
        self._error = error
        self.calls: list[tuple[str, Any]] = []

    def select(self, *args: Any, **kwargs: Any) -> "FakeQueryBuilder":
        self.calls.append(("select", args))
        return self

    def insert(self, payload: Any, **kwargs: Any) -> "FakeQueryBuilder":
        self.calls.append(("insert", payload))
        return self

    def update(self, payload: Any, **kwargs: Any) -> "FakeQueryBuilder":
        self.calls.append(("update", payload))
        return self

    def upsert(self, payload: Any, **kwargs: Any) -> "FakeQueryBuilder":
        self.calls.append(("upsert", (payload, kwargs)))
        return self

    def delete(self, **kwargs: Any) -> "FakeQueryBuilder":
        self.calls.append(("delete", kwargs))
        return self

    def eq(self, col: str, val: Any) -> "FakeQueryBuilder":
        self.calls.append(("eq", (col, val)))
        return self

    def in_(self, col: str, vals: list[Any]) -> "FakeQueryBuilder":
        self.calls.append(("in_", (col, vals)))
        return self

    def order(self, col: str, desc: bool = False) -> "FakeQueryBuilder":
        self.calls.append(("order", (col, desc)))
        return self

    def limit(self, count: int) -> "FakeQueryBuilder":
        self.calls.append(("limit", count))
        return self

    def execute(self) -> MagicMock:
        if self._error is not None:
            raise self._error
        resp = MagicMock()
        resp.data = self._data
        return resp


@pytest.fixture
def make_fake_supabase():
    """Factory returning a configurable mock Supabase client."""

    def _factory(table_builders: dict[str, FakeQueryBuilder] | None = None) -> MagicMock:
        builders = table_builders or {}
        client = MagicMock()

        def _table(name: str) -> FakeQueryBuilder:
            return builders.get(name, FakeQueryBuilder())

        client.table.side_effect = _table
        return client

    return _factory
