# Tasks: Melhoria de UX e Produtividade no QA Governance (`ux-produtividade-qa`)

> **Nota de governança (SDD):** Nenhuma tarefa abaixo deve ser executada em arquivos `.py`, `requirements.txt` ou testes antes da aprovação explícita desta proposta pelo usuário.

## 1. Configuração, Dependências e Validação de Mídia

- [x] 1.1 Adicionar `openpyxl` (suporte a planilhas `.xlsx` compatível com Python 3.13) e `pillow` (já usado pelo Streamlit, explicitado para validação de imagens) em `requirements.txt` mantendo `plotly>=5.24.0,<6.0.0` e `kaleido==0.2.1`, sincronizando `./venv` via `./venv/bin/pip install -r requirements.txt -r requirements-dev.txt` e confirmando importação de `openpyxl`, `PIL` e exportação PNG do `kaleido` em `./venv/bin/python`.
- [x] 1.2 Definir em `app/config.py` os catálogos `CRITERIA_TEMPLATES`, `TEST_TEMPLATES`, `EVIDENCE_ALLOWED_MIME_TYPES` e `EVIDENCE_MAX_BYTES`, criando `app/services/media_validation.py` (`validate_evidence_image`) para validar tamanho, assinatura binária, decodificação via Pillow e MIME compatível (`image/png`, `image/jpeg`); verificar com testes unitários em `tests/test_qa_logic.py` via `./venv/bin/pytest -k media`.
- [x] 1.3 Integrar `validate_evidence_image` em `upload_and_link_evidence` (`app/repositories/evidence_repo.py`) antes de chamar `client.storage.from_("evidencias").upload(...)` e extrair componente compartilhado de upload em `app/ui/components/evidence_uploader.py` (com invalidação de `st.session_state["pdf_final"]` após upload); validar em `tests/test_supabase_and_repos.py` que arquivos falsos/corrompidos são rejeitados sem acionar o Storage.

## 2. Criação Rápida, Templates e Autopreenchimento Contextual

- [x] 2.1 Implementar helpers puros em `app/services/qa_logic.py` para sugerir valores recorrentes do ciclo (`suggest_criterion_defaults`, `suggest_test_defaults`) e aplicar templates de critérios e casos de teste, cobrindo casos vazios, `NaN` e histórico misto com testes unitários em `tests/test_qa_logic.py` via `./venv/bin/pytest`.
- [x] 2.2 Estender `create_empty_criterion` / `create_criterion` (`app/repositories/criteria_repo.py`) e `create_empty_test` / `create_test` (`app/repositories/tests_repo.py`) para aceitar payload inicial preenchido (validando campos obrigatórios e gerando próximo `CA-XXX` / `CT-XXX`), verificando via testes mockados em `tests/test_supabase_and_repos.py`.
- [x] 2.3 Atualizar `app/ui/tabs/criteria.py` e `app/ui/tabs/execution.py` com painel/expander de criação rápida guiada por template, autopreenchimento inteligente dos campos recorrentes e confirmação visual destacando o ID criado; validar renderização e criação via `AppTest` em `tests/test_pdf_and_ui.py`.

## 3. Clonagem de Casos de Teste e de Ciclos de Execução

- [x] 3.1 Implementar preparação pura de clones em `app/services/qa_logic.py` (`build_cloned_test_rows`) garantindo geração sequencial de novos `CT-XXX` sobre os IDs do ciclo destino e opção explícita de preservar ou resetar `status="Pendente"` e `observacao=""`, validando com testes em `tests/test_qa_logic.py`.
- [x] 3.2 Adicionar `clone_tests` em `app/repositories/tests_repo.py` (clonagem no mesmo ciclo ou para outro `exec_id`) e `clone_cycle` em `app/repositories/cycles_repo.py` (cópia de ciclo com critérios e casos de teste, reset opcional e compensação removendo o ciclo criado caso falhe a cópia dos filhos, sem copiar evidências antigas); validar cenários de sucesso e rollback compensatório em `tests/test_supabase_and_repos.py`.
- [x] 3.3 Expor clonagem de ciclo na barra lateral (`app/ui/sidebar.py`) e duplicação/cópia de casos de teste selecionados na aba Execução (`app/ui/tabs/execution.py`), cobrindo os fluxos com `AppTest` em `tests/test_pdf_and_ui.py`.

## 4. Importação em Lote (CSV, JSON e XLSX)

- [x] 4.1 Criar `app/services/importers.py` para parsing e validação em lote de critérios e casos de teste a partir de `.csv`, `.json` e `.xlsx` (mapeamento tolerante de colunas, relatório de erros por linha, geração automática de IDs ausentes e resolução de duplicidades `skip`/`overwrite`/`rename`), validando todos os formatos e erros em `tests/test_qa_logic.py` (ou `tests/test_importers.py`) via `./venv/bin/pytest`.
- [x] 4.2 Adicionar operações em lote `import_criteria_batch` (`app/repositories/criteria_repo.py`) e `import_tests_batch` (`app/repositories/tests_repo.py`) usando inserção/atualização não destrutiva por chave, testando inserção, atualização e preservação de registros existentes em `tests/test_supabase_and_repos.py`.
- [x] 4.3 Integrar seção de importação em lote com pré-visualização tabular, seletor de estratégia de duplicidade e resumo quantitativo nas abas `app/ui/tabs/criteria.py` e `app/ui/tabs/execution.py`, validando via `AppTest` em `tests/test_pdf_and_ui.py`.

## 5. Fluxo Ágil de Execução, Filtros e Integração Final

- [x] 5.1 Adicionar helper puro de filtragem (`filter_tests_df`) e merge seguro de edições filtradas em `app/services/qa_logic.py`, além de `update_test_execution` em `app/repositories/tests_repo.py` para atualização pontual de `status` e `observacao` sem risco de excluir casos ocultos por filtro; validar com testes em `tests/test_qa_logic.py` e `tests/test_supabase_and_repos.py`.
- [x] 5.2 Atualizar `app/ui/tabs/execution.py` com filtros práticos (módulo, status, busca textual), painel de execução rápida (troca imediata de status, registro direto de observação, atalho de registro de falha/bug via `create_bug` e upload direto de evidência via componente compartilhado) e refatorar `app/ui/tabs/export.py` para reutilizar o componente compartilhado de upload; validar via `AppTest` em `tests/test_pdf_and_ui.py`.
- [x] 5.3 Executar verificação integrada completa (`./venv/bin/pytest -v` e `./venv/bin/python -m py_compile QaGovernance.py`), confirmar geração de gráficos/PDF com `plotly<6` + `kaleido==0.2.1` sem regressões e atualizar `README.md` documentando as novas capacidades de produtividade e dependência `openpyxl`.
