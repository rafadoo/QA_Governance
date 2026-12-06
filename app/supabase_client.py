"""Inicialização segura do cliente Supabase e tratamento uniforme de erros de API."""

from __future__ import annotations

import logging
from typing import Any, Callable, Mapping, TypeVar

from supabase import Client, create_client

logger = logging.getLogger(__name__)

T = TypeVar("T")


class SecretsConfigError(RuntimeError):
    """Erro disparado quando SUPABASE_URL ou SUPABASE_KEY estão ausentes ou inválidos."""


class SupabaseConnectionError(RuntimeError):
    """Erro disparado quando a criação do cliente Supabase falha inesperadamente."""


class RepositoryError(RuntimeError):
    """Erro padronizado para falhas em consultas/mutações no Supabase ou Storage."""


def get_supabase_credentials(secrets_mapping: Mapping[str, Any]) -> tuple[str, str]:
    """Extrai e valida SUPABASE_URL e SUPABASE_KEY de um mapeamento de secrets."""
    try:
        url = secrets_mapping["SUPABASE_URL"]
        key = secrets_mapping["SUPABASE_KEY"]
    except (KeyError, FileNotFoundError) as exc:
        raise SecretsConfigError(
            "Configure as chaves SUPABASE_URL e SUPABASE_KEY nos Secrets do Streamlit."
        ) from exc
    except Exception as exc:
        raise SecretsConfigError(
            "Não foi possível ler os Secrets do Streamlit (SUPABASE_URL e SUPABASE_KEY)."
        ) from exc

    if not isinstance(url, str) or not url.strip() or not isinstance(key, str) or not key.strip():
        raise SecretsConfigError(
            "As chaves SUPABASE_URL e SUPABASE_KEY nos Secrets não podem estar vazias."
        )

    return url.strip(), key.strip()


def init_supabase_client(
    secrets_mapping: Mapping[str, Any] | None = None,
    client_factory: Callable[[str, str], Client] = create_client,
) -> Client:
    """Inicializa o cliente Supabase diferenciando erros de Secrets de falhas de conexão."""
    if secrets_mapping is None:
        import streamlit as st

        secrets_mapping = st.secrets

    url, key = get_supabase_credentials(secrets_mapping)

    try:
        return client_factory(url, key)
    except Exception as exc:
        logger.exception("Falha inesperada ao inicializar o cliente Supabase.")
        raise SupabaseConnectionError(
            "Falha ao conectar ao serviço Supabase. Verifique a URL, a chave e a rede."
        ) from exc


def execute_query(operation: str, fn: Callable[[], T]) -> T:
    """Executa uma operação Supabase encapsulando exceções em RepositoryError."""
    try:
        return fn()
    except RepositoryError:
        raise
    except Exception as exc:
        logger.exception("Erro ao %s no Supabase.", operation)
        raise RepositoryError(f"Erro ao {operation}. Tente novamente.") from exc
