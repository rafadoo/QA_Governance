# Tasks: Melhoria de Gestão — Projetos, Dashboard e Relatório PDF

## 1. Domínio, Metadados de Projetos/Ciclos e Migração SQL

- [x] 1.1 Criar o script idempotente `migrations/002_ciclos_gestao_metadados.sql` adicionando `projeto`, `status_ciclo` (padrão `'Em Andamento'`) e `descricao` na tabela `public.execucoes`, e definir as constantes de status de ciclo (`CICLO_STATUS_OPCOES`) e paletas semânticas de bugs em `app/config.py`; verificar que a sintaxe SQL é idempotente (`ADD COLUMN IF NOT EXISTS`) e que as constantes são importadas sem erro via `./venv/bin/python`.
- [x] 1.2 Implementar funções puras em `app/services/qa_logic.py` para cálculo de estado atual e prontidão (`compute_cycle_health_summary`), saúde consolidada por módulo (`build_module_health_df`), filtragem de critérios (`filter_criteria_df` e mesclagem segura via helper compartilhado com testes), além de helpers de quebra/abreviação de textos e tokens longos (`wrap_label`, `soft_wrap_long_tokens`); validar todos os cenários com testes unitários em `tests/test_qa_logic.py` via `./venv/bin/pytest tests/test_qa_logic.py`.
- [x] 1.3 Atualizar `app/repositories/cycles_repo.py` para suportar `projeto`, `status_ciclo` e `descricao` em `list_cycles`, `create_cycle` e nova função `update_cycle` (com fallback automático caso as colunas opcionais ainda não existam no Supabase), ordenação priorizando ciclos ativos e mais recentes, e cópia de vínculos N:N (`criterio_caso_vinculos`) em `clone_cycle` com compensação em caso de falha; cobrir criação, atualização, fallback e clonagem N:N em `tests/test_supabase_and_repos.py` via `./venv/bin/pytest tests/test_supabase_and_repos.py`.

## 2. Gestão de Projetos/Ciclos na Barra Lateral e Orquestração

- [x] 2.1 Atualizar `app/ui/sidebar.py` para incluir busca textual e filtro de status/arquivados na seleção de ciclos, campos opcionais (`Projeto`, `Status`, `Descrição`) na criação, expander de edição de metadados/status/arquivamento do ciclo ativo (invalidando o cache `pdf_final` ao atualizar) e retornar ou disponibilizar os metadados do ciclo selecionado; verificar o fluxo via testes em `tests/test_pdf_and_ui.py` usando `./venv/bin/pytest`.
- [x] 2.2 Atualizar `QaGovernance.py` para exibir cabeçalho/contexto legível do projeto e ciclo ativo (sem cortes de título longo) e repassar `df_c`, `links`, `evidences`, `df_bugs`, metadados do ciclo ativo e listagem de ciclos acessíveis para `render_dashboard_tab` e `render_export_tab`; validar inicialização e fluxo principal via `./venv/bin/pytest tests/test_pdf_and_ui.py`.

## 3. Aprimoramento do Dashboard e Legibilidade de Gráficos

- [x] 3.1 Refatorar `app/services/charts.py` para pré-agregar dados antes da plotagem, normalizar valores vazios/`NaN` (`"Sem Módulo"`, `"Pendente"`, `"Não Informada"`), aplicar cores semânticas nos gráficos de testes e bugs, alternar automaticamente `"Módulos"` para barras horizontais quando houver nomes longos ou mais de 5 módulos (preservando nome completo no tooltip) e configurar dimensões/margens adequadas para exportação Kaleido PNG; validar em `tests/test_pdf_and_ui.py` com casos de módulos longos e valores `NaN`.
- [x] 3.2 Aprimorar `app/ui/tabs/dashboard.py` mantendo compatibilidade com chamadas existentes e adicionando: faixa executiva com título completo e badge de prontidão, cartões de KPI (total de casos, % executado, % OK, falhas/bloqueios, cobertura N:N, bugs abertos/críticos), gráficos responsivos, tabela de saúde por módulo, lista objetiva de bloqueios/pendências e visão resumida de projetos/ciclos acessíveis; validar cenários com dados completos, vazios e somente bugs via `AppTest` em `tests/test_pdf_and_ui.py`.

## 4. Aprimoramento do Relatório PDF e Legibilidade de Textos Longos

- [x] 4.1 Refatorar `app/services/pdf_report.py` (`QAReport` e `gerar_pdf_completo`, aceitando opcionalmente `df_bugs`, `links` e `cycle_meta`) para implementar: capa com fluxo dinâmico sem sobreposição, cabeçalho ajustado às margens e rodapé paginado (`Página X de Y`), quebra segura de tokens contínuos longos, Sumário Executivo com KPIs + percentuais + checagem de altura para gráficos, tabelas multi-linha com repetição de cabeçalho para Critérios (sem truncar `Descricao`, exibindo cobertura N:N) e Defeitos (`df_bugs`), mini-tabela sem sobreposição para `MÓDULO`/`STATUS` nos casos, lista de critérios vinculados e dimensionamento proporcional de imagens de evidência com legenda; validar em `tests/test_pdf_and_ui.py` com títulos longos, descrições de 500+ caracteres, tokens sem espaço, imagens retrato altas e bugs.
- [x] 4.2 Atualizar `app/ui/tabs/export.py` para encaminhar `df_bugs`, `links` e metadados do ciclo para `gerar_pdf_completo` e sanitizar o nome do arquivo no botão `"Baixar PDF"` (`QA_{slug}.pdf` com limite seguro de caracteres); validar comportamento com título contendo caracteres especiais e extensão longa em `tests/test_pdf_and_ui.py`.

## 5. Legibilidade e Filtros nas Abas Critérios e Execução

- [x] 5.1 Atualizar `app/ui/tabs/criteria.py` adicionando filtros por módulo, status, prioridade e busca textual (integrados ao filtro de sem vínculo), contagem filtrada, colunas configuradas para leitura confortável de descrições longas e salvamento seguro preservando linhas ocultas pelos filtros; adicionar verificação automatizada do fluxo de filtragem e mesclagem.
- [x] 5.2 Atualizar `app/ui/tabs/execution.py` para substituir `st.text` na Execução Rápida por exibição com quebra automática de linha para título, módulo, passos e resultado esperado longos, além de exibir identificação legível dos critérios vinculados sem truncamento abrupto; validar ausência de regressões na aba Execução via `./venv/bin/pytest`.

## 6. Verificação Integrada e Documentação

- [x] 6.1 Executar a suíte completa `./venv/bin/pytest` após todas as alterações e confirmar que `README.md` reflete a nova migração `migrations/002_ciclos_gestao_metadados.sql` e os aprimoramentos de gestão, dashboard e PDF.

## Workflow follow-up

- Aguardar aprovação explícita do usuário antes de iniciar a implementação em código (`.py`/`.sql`).
- Após aprovação e implementação concluída, executar `openspec archive "melhoria-de-gestao"` para consolidar os deltas nas especificações principais.
