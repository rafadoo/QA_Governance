# Tasks: Auditoria Técnica e Plano de Melhorias — QA Governance

> **Nota de governança (SDD):** Nenhuma tarefa abaixo deve ser executada em arquivos `.py` antes da revisão e aprovação explícita desta proposta pelo usuário.

## 1. Ambiente, Qualidade e Base de Testes (`./venv`)

- [x] 1.1 Adicionar `pytest` (e `pytest-mock` / `ruff` em `requirements-dev.txt` ou `requirements.txt` conforme definição) e instalar exclusivamente no `./venv` via `./venv/bin/pip`, verificando com `./venv/bin/pytest --version`.
- [x] 1.2 Criar estrutura inicial de testes em `tests/` com fixtures de DataFrames (`df_c`, `df_t`, `df_bugs`) e mock do cliente Supabase, verificando descoberta via `./venv/bin/pytest --collect-only`.

## 2. Organização Modular do Código

- [x] 2.1 Criar `app/config.py` centralizando `STATUS_OPCOES`, `PRIORIDADE_OPCOES`, `BUG_STATUS_OPCOES`, `AMBIENTE_OPCOES` e `CORES_GRAF` (incluindo cor para `"N/A"`), mantendo compatibilidade com `QaGovernance.py` e validando importação via `./venv/bin/python`.
- [x] 2.2 Criar `app/supabase_client.py` com inicialização segura de `st.secrets` (separando `KeyError`/`FileNotFoundError` de falhas inesperadas de `create_client`), logging e helper de tratamento de erros de API; cobrir com testes unitários mockados em `./venv/bin/pytest`.
- [x] 2.3 Criar camada de serviços puros em `app/services/qa_logic.py` (cálculo do próximo ID automático sem bare `except:`, sanitização de `NaN`/`None` em linhas de DataFrame, cálculo de `status_integracao` usando `pd.isna`, sanitização de nomes de arquivo e validação de formulários) com testes unitários cobrindo casos de borda em `./venv/bin/pytest`.
- [x] 2.4 Criar camada de repositórios em `app/repositories/` (`auth_repo.py`, `cycles_repo.py`, `criteria_repo.py`, `tests_repo.py`, `bugs_repo.py`, `evidence_repo.py`) com ordenação determinística, consulta única de bugs por ciclo e tratamento uniforme de exceções, validada com testes unitários mockados em `./venv/bin/pytest`.

## 3. Correções Críticas de Bugs e Integridade de Dados

- [x] 3.1 Corrigir em `app/ui/tabs/dashboard.py` a indentação do bloco `"Indicadores de Defeitos"` para dentro da aba `"Dashboard"` (`tabs[0]`) e adicionar estado vazio informativo quando `df_t` estiver vazio; validar com teste de renderização/smoke ou verificação de fluxo.
- [x] 3.2 Substituir o padrão `delete` total + `insert` linha a linha em `criterios` e `casos_teste` por validação prévia (`ID` obrigatório e único), sanitização de `NaN` e sincronização por diff (`upsert` + remoção apenas de itens excluídos), verificando via `./venv/bin/pytest` que falhas simuladas não apagam dados existentes.
- [x] 3.3 Corrigir em `bugs` o cálculo de `status_integracao` para tratar `NaN`/`None` como `"Nao Integrado"`, incluir `funcionalidade` no payload de atualização e remover a consulta duplicada à tabela `bugs`, validando com testes em `./venv/bin/pytest`.
- [x] 3.4 Alterar a seleção de ciclo ativo na barra lateral para usar `id` único com `format_func` em vez de lookup por `titulo`, adicionando validação de título não vazio na criação de ciclos e verificando cenário de títulos repetidos em testes unitários.

## 4. Segurança e Tratamento de Erros

- [x] 4.1 Posicionar `st.set_page_config` como primeira chamada Streamlit em `QaGovernance.py` (removendo o espaço extra no título) e garantir quebra de linha final (EOF) nos arquivos Python, verificando compilação com `./venv/bin/python -m py_compile`.
- [x] 4.2 Atualizar o fluxo de login (`auth_repo.py` / `app/ui/login.py`) para validar campos não vazios, verificar senha com hash seguro (com plano de migração definido para senhas legadas em `usuarios` ou Supabase Auth) e remover `senha` do objeto salvo em `st.session_state["user"]`; validar com testes em `./venv/bin/pytest`.
- [x] 4.3 Envolver todas as chamadas de leitura/escrita no Supabase e Storage com tratamento de exceção (`try/except` específico + `logging` + `st.error` amigável), eliminando todos os `except:` nus remanescentes e validando com testes de falha simulada em `./venv/bin/pytest`.

## 5. Motor de PDF, Storage e Apoio às Sprints

- [x] 5.1 Refatorar `app/services/pdf_report.py` (`QAReport` / `gerar_pdf_completo`) para receber `evs_data` como parâmetro, suportar UTF-8/Unicode sem falhar em `helvetica`, usar `multi_cell` em títulos longos, validar `response.raise_for_status()`/`Content-Type` no download de imagens e limpar `tmp_path` em bloco `finally`; validar geração de PDF com caracteres especiais e ciclo vazio via `./venv/bin/pytest`.
- [x] 5.2 Atualizar `app/ui/tabs/export.py` para gerar gráficos `fig_pie`/`fig_bar` de forma independente da aba Dashboard (tratando ciclos sem casos de teste sem `NameError`), limpar `t1`/`t2` em `finally`, bloquear upload de evidências sem `target` válido, sanitizar nomes de arquivo no Storage e invalidar `st.session_state["pdf_final"]` ao trocar de ciclo; testar com `./venv/bin/pytest`.
- [x] 5.3 Refatorar `QaGovernance.py` para orquestrar apenas as camadas `app/ui/` e `app/repositories/`, mantendo interface e fluxos atuais das 5 abas para apoio contínuo às sprints.

## 6. Verificação Integrada e Documentação

- [x] 6.1 Executar toda a suíte de testes (`./venv/bin/pytest`) e checagem de sintaxe/compilação (`./venv/bin/python -m py_compile QaGovernance.py`), garantindo zero falhas.
- [x] 6.2 Atualizar [README.md](../../../README.md) com a nova estrutura modular, instruções de testes (`./venv/bin/pytest`) e eventuais requisitos de migração de senha/Secrets.
