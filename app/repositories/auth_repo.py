"""Repositório de autenticação e manutenção segura de sessão de usuários."""

from __future__ import annotations

import logging
from typing import Any

from supabase import Client

from app.services.qa_logic import (
    hash_password,
    sanitize_user_session,
    validate_non_empty,
    verify_password,
)
from app.supabase_client import execute_query

logger = logging.getLogger(__name__)


def authenticate_user(client: Client, email: str, password: str) -> dict[str, Any] | None:
    """Autentica usuário por e-mail e senha sem expor senha na consulta nem na sessão."""
    clean_email = validate_non_empty(email, "E-mail corporativo")
    clean_password = validate_non_empty(password, "Senha")

    def _query_user() -> list[dict[str, Any]]:
        resp = (
            client.table("usuarios")
            .select("id, nome, email, senha, pode_ver_todos")
            .eq("email", clean_email)
            .limit(1)
            .execute()
        )
        return resp.data or []

    rows = execute_query("autenticar usuário", _query_user)
    if not rows:
        return None

    user_row = rows[0]
    is_valid, needs_rehash = verify_password(clean_password, user_row.get("senha"))
    if not is_valid:
        return None

    if needs_rehash and user_row.get("id") is not None:
        try:
            hashed = hash_password(clean_password)
            client.table("usuarios").update({"senha": hashed}).eq("id", user_row["id"]).execute()
        except Exception:
            logger.warning(
                "Não foi possível atualizar o hash legado do usuário id=%s.",
                user_row.get("id"),
            )

    return sanitize_user_session(user_row)
