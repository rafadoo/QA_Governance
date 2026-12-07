"""Configurações e constantes de domínio do QA Governance."""

from __future__ import annotations

APP_TITLE = "QA Governance"
APP_LAYOUT = "wide"

STATUS_OPCOES = ["Pendente", "Em Execucao", "OK", "Falha", "Bloqueado", "N/A"]
PRIORIDADE_OPCOES = ["Baixa", "Media", "Alta", "Critica"]
BUG_STATUS_OPCOES = ["Novo", "Em Correção", "Validado", "Cancelado"]
AMBIENTE_OPCOES = ["Desenvolvimento", "Homologação", "Produção"]
CICLO_STATUS_OPCOES = ["Planejamento", "Em Andamento", "Concluído", "Arquivado"]
BUG_OPEN_STATUSES = ("Novo", "Em Correção")
BUG_CRITICAL_PRIORITIES = ("Critica", "Alta")

CORES_GRAF = {
    "OK": "#4b4c6a",
    "Falha": "#780096",
    "Pendente": "#c2c7cd",
    "Bloqueado": "#5f365e",
    "Em Execucao": "#848dae",
    "N/A": "#9aa0a6",
}

CORES_BUG_PRIO = {
    "Critica": "#780096",
    "Alta": "#b83b5e",
    "Media": "#f08a5d",
    "Baixa": "#4b4c6a",
    "Não Informada": "#9aa0a6",
}

CORES_BUG_INTEGRACAO = {
    "Integrado": "#2e7d32",
    "Nao Integrado": "#780096",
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
EVIDENCE_ALLOWED_MIME_TYPES = ("image/png", "image/jpeg")
EVIDENCE_MAX_BYTES = 5 * 1024 * 1024  # 5 MB

CRITERIA_TEMPLATES: dict[str, dict[str, str]] = {
    "Personalizado (em branco)": {
        "Funcionalidade": "",
        "Descricao": "",
        "Tipo": "Funcional",
        "Prioridade": "Media",
        "Responsavel": "",
    },
    "Fluxo de Autenticação / Permissão": {
        "Funcionalidade": "Autenticação",
        "Descricao": "Garantir que apenas usuários autenticados com perfil autorizado acessem o recurso e recebam feedback claro em caso de credenciais inválidas.",
        "Tipo": "Segurança",
        "Prioridade": "Alta",
        "Responsavel": "QA",
    },
    "Validação de Formulário e Persistência": {
        "Funcionalidade": "Cadastro",
        "Descricao": "Validar obrigatoriedade de campos, mensagens de erro amigáveis e persistência íntegra após confirmação.",
        "Tipo": "Funcional",
        "Prioridade": "Alta",
        "Responsavel": "QA",
    },
    "Integração Externa / API": {
        "Funcionalidade": "Integrações",
        "Descricao": "Assegurar tratamento resiliente de timeouts, códigos HTTP de erro e consistência do payload enviado/recebido.",
        "Tipo": "Integração",
        "Prioridade": "Critica",
        "Responsavel": "QA",
    },
}

TEST_TEMPLATES: dict[str, dict[str, str]] = {
    "Personalizado (em branco)": {
        "Funcionalidade": "",
        "Titulo": "",
        "Passos": "",
        "Esperado": "",
    },
    "Login / Acesso com Sucesso": {
        "Funcionalidade": "Autenticação",
        "Titulo": "Validar login com credenciais válidas",
        "Passos": "1. Acessar a tela de login\n2. Informar e-mail e senha válidos\n3. Clicar em Acessar",
        "Esperado": "Usuário autenticado e redirecionado para o painel principal sem erros.",
    },
    "Validação de Campo Obrigatório": {
        "Funcionalidade": "Cadastro",
        "Titulo": "Bloquear envio com campos obrigatórios vazios",
        "Passos": "1. Abrir formulário de cadastro\n2. Deixar campo obrigatório em branco\n3. Acionar salvar",
        "Esperado": "Sistema exibe aviso de validação claro e não persiste registro inválido.",
    },
    "Fluxo CRUD / Edição e Persistência": {
        "Funcionalidade": "Gestão",
        "Titulo": "Criar, editar e confirmar persistência após recarga",
        "Passos": "1. Criar novo registro com dados válidos\n2. Editar um atributo\n3. Salvar e recarregar a página",
        "Esperado": "Alterações permanecem persistidas corretamente após o recarregamento.",
    },
    "Regressão de Exportação / Relatório": {
        "Funcionalidade": "Relatórios",
        "Titulo": "Gerar e baixar relatório completo sem falhas",
        "Passos": "1. Selecionar ciclo com dados cadastrados\n2. Acionar geração do relatório\n3. Realizar download do arquivo",
        "Esperado": "Arquivo gerado com sucesso contendo sumário, itens e evidências vinculadas.",
    },
}
