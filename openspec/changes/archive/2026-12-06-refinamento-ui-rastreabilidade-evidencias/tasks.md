# Tasks: Refinamento de Estado e Sincronização na UI (`refinamento-ui-rastreabilidade-evidencias`)

> **Nota de governança (SDD):** Nenhuma tarefa abaixo deve ser executada em arquivos `.py` ou testes antes da aprovação explícita desta proposta pelo usuário.

## 1. Helpers Compartilhados de Sincronização e Upload

- [x] 1.1 Criar helper de sincronização de `st.session_state` por assinatura de dados do servidor (em `app/ui/components/state_sync.py` ou módulo compartilhado em `app/ui/components/`) para atualizar widgets stateful (`multiselect`, `selectbox`, `text_area`) apenas quando o dado persistido mudar, validando o comportamento via teste unitário/AppTest em `tests/test_pdf_and_ui.py` (`./venv/bin/pytest tests/test_pdf_and_ui.py -k sync -v`).
- [x] 1.2 Atualizar `render_evidence_uploader` em `app/ui/components/evidence_uploader.py` para gravar confirmação em sessão e executar `st.rerun()` após upload concluído com sucesso (mantendo `invalidate_cycle_pdf_cache(exec_id)`), verificando via `AppTest` que a mensagem de sucesso e a atualização imediata de listagem funcionam em `tests/test_pdf_and_ui.py`.

## 2. Refinamento das Abas Critérios, Execução e Evidências

- [x] 2.1 Atualizar `app/ui/tabs/criteria.py` para exibir resumo visível de cobertura/prontidão diretamente na aba, sincronizar `crit_link_tests_{exec_id}_{selected_crit}` via helper de assinatura quando `links` mudar em outra aba, invalidar `pdf_final` em `"➕ Novo Critério"` e `"Criar Critério Rápido"`, e executar `st.rerun()` com flash message em `"Salvar Critérios"`; validar via `AppTest` em `tests/test_pdf_and_ui.py`.
- [x] 2.2 Atualizar `app/ui/tabs/execution.py` e `QaGovernance.py` (passando `available_cycles` explicitamente) para sincronizar `quick_crits`, `quick_status` e `quick_obs` com alterações vindas da aba Critérios/grade/importação, invalidar `pdf_final` na criação de casos e clonagem para o ciclo ativo, executar `st.rerun()` com flash em `"Salvar Execução"` e exibir flash após upload em Execução Rápida; validar via `AppTest` em `tests/test_pdf_and_ui.py`.
- [x] 2.3 Atualizar `app/ui/tabs/evidences.py` para exibir flash message pós-upload do `render_evidence_uploader`, evitar prefixo `{tid}_` duplicado em `file_name` no `st.download_button` e usar chave estável por registro de evidência (`ev.get("id", idx)`), validando via `AppTest` em `tests/test_pdf_and_ui.py`.

## 3. Verificação Integrada e Compatibilidade

- [x] 3.1 Executar `./venv/bin/python -m py_compile QaGovernance.py`, `./venv/bin/python -m compileall -q app tests` e `./venv/bin/pytest -v`, confirmando que todos os testes unitários, de repositórios e `AppTest` passam sem regressões e com total compatibilidade com Python 3.12/3.13, Streamlit, `plotly<6`, `kaleido==0.2.1` e `fpdf2`.
