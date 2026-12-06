"""Configurações e constantes de domínio do QA Governance."""

from __future__ import annotations

APP_TITLE = "QA Governance"
APP_LAYOUT = "wide"

STATUS_OPCOES = ["Pendente", "Em Execucao", "OK", "Falha", "Bloqueado", "N/A"]
PRIORIDADE_OPCOES = ["Baixa", "Media", "Alta", "Critica"]
BUG_STATUS_OPCOES = ["Novo", "Em Correção", "Validado", "Cancelado"]
AMBIENTE_OPCOES = ["Desenvolvimento", "Homologação", "Produção"]

CORES_GRAF = {
    "OK": "#4b4c6a",
    "Falha": "#780096",
    "Pendente": "#c2c7cd",
    "Bloqueado": "#5f365e",
    "Em Execucao": "#848dae",
    "N/A": "#9aa0a6",
}

CRITERIOS_DB_FIELDS = (
    "crit_id",
    "funcionalidade",
    "descricao",
    "tipo",
    "prioridade",
    "responsavel",
    "status",
)
CRITERIOS_COLUMNS = [
    "ID",
    "Funcionalidade",
    "Descricao",
    "Tipo",
    "Prioridade",
    "Responsavel",
    "Status",
]

TESTES_DB_FIELDS = (
    "test_id",
    "funcionalidade",
    "titulo",
    "passos",
    "esperado",
    "status",
    "observacao",
)
TESTES_COLUMNS = [
    "ID",
    "Funcionalidade",
    "Titulo",
    "Passos",
    "Esperado",
    "Status",
    "Observacao",
]

BUGS_COLUMNS = [
    "id",
    "exec_id",
    "titulo",
    "descricao",
    "aplicacao",
    "ambiente",
    "prioridade",
    "funcionalidade",
    "status",
    "id_externo",
    "status_integracao",
]

USER_SESSION_KEYS = ("id", "nome", "email", "pode_ver_todos")
EVIDENCE_ALLOWED_TYPES = ("png", "jpg", "jpeg")
