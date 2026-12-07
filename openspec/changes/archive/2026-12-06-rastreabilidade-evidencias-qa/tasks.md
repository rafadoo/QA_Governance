# Tasks: Rastreabilidade N:N e Consulta Dedicada de Evidências (`rastreabilidade-evidencias-qa`)

> **Nota de governança (SDD):** Nenhuma tarefa abaixo deve ser executada em arquivos `.py`, scripts em `migrations/` ou testes antes da aprovação explícita desta proposta pelo usuário.

## 1. Migração SQL e Camada de Dados de Rastreabilidade N:N

- [x] 1.1 Criar o arquivo `migrations/001_criterio_caso_vinculos.sql` com as constraints `UNIQUE (exec_id, crit_id)` em `criterios` e `UNIQUE (exec_id, test_id)` em `casos_teste`, a tabela `public.criterio_caso_vinculos` com FKs compostas (`ON DELETE CASCADE`), restrição `UNIQUE (exec_id, crit_id, test_id)`, índices de consulta e RLS habilitado; validar a sintaxe e estrutura do SQL com o contrato descrito em `design.md`.
- [x] 1.2 Implementar helpers puros de rastreabilidade em `app/services/qa_logic.py` (`build_criteria_coverage_df`, `filter_unlinked_criteria`, extensão de `filter_tests_df` para `only_unlinked` e `diff_link_targets`), cobrindo critérios sem vínculo, múltiplos casos por critério (precedência de falha/bloqueio/OK) e casos sem critério via testes unitários em `tests/test_qa_logic.py` (`./venv/bin/pytest tests/test_qa_logic.py -v`).
- [x] 1.3 Criar o repositório `app/repositories/links_repo.py` (`fetch_links`, `sync_links_for_criterion`, `sync_links_for_test`) com tratamento uniforme via `execute_query` e verificação de idempotência/erros em `tests/test_supabase_and_repos.py` (`./venv/bin/pytest tests/test_supabase_and_repos.py -v`).

## 2. Cobertura e Associação N:N nas Abas Critérios e Execução

- [x] 2.1 Atualizar `app/ui/tabs/criteria.py` para exibir indicadores de cobertura por critério (quantidade de casos vinculados, IDs associados e status consolidado), filtro rápido para critérios sem vínculo e associação múltipla de casos a partir do critério selecionado (invalidando `st.session_state["pdf_final"]`), validando via `AppTest` em `tests/test_pdf_and_ui.py`.
- [x] 2.2 Atualizar `app/ui/tabs/execution.py` com filtro rápido `"Somente sem critério vinculado"`, associação múltipla de critérios de aceite na Execução Rápida (invalidando `st.session_state["pdf_final"]` após salvar) e listagem das evidências já vinculadas ao caso em foco, validando via `AppTest` em `tests/test_pdf_and_ui.py`.

## 3. Aba Dedicada de Consulta de Evidências e Navegação Contextual

- [x] 3.1 Estender `app/repositories/evidence_repo.py` (incluindo metadados completos em `fetch_evidences` e helper `fetch_evidence_image_bytes` com validação via `validate_evidence_image` e tratamento resiliente de falhas HTTP/MIME/Pillow), adicionando testes unitários com mocks em `tests/test_supabase_and_repos.py`.
- [x] 3.2 Criar `app/ui/tabs/evidences.py` para consulta de evidências por caso e status de execução, visualização ampliada segura, acesso/download ao anexo e degradação graciosa para arquivos antigos inválidos, além de centralizar `invalidate_cycle_pdf_cache` em `app/ui/components/evidence_uploader.py`; validar via `AppTest` em `tests/test_pdf_and_ui.py`.
- [x] 3.3 Integrar a aba `"Evidências"` em `QaGovernance.py` (com `st.tabs(..., key="main_tabs", on_change="rerun")`), conectar o botão de consulta contextual da Execução Rápida em `app/ui/tabs/execution.py` preservando `exec_id` e `test_id` via `st.session_state["evidence_view_context"]` (limpando contexto obsoleto em `app/ui/sidebar.py` ao trocar de ciclo) e validar o fluxo ponta a ponta via `AppTest` em `tests/test_pdf_and_ui.py`.

## 4. Verificação Integrada e Documentação

- [x] 4.1 Executar `./venv/bin/python -m py_compile QaGovernance.py`, `./venv/bin/python -m compileall -q app tests` e `./venv/bin/pytest -v`, confirmando compatibilidade com `plotly<6`, `kaleido==0.2.1`, `fpdf2`, `openpyxl` e `Pillow` sem regressões, e atualizar `README.md` documentando `migrations/001_criterio_caso_vinculos.sql`, rastreabilidade N:N e a aba `"Evidências"`.
