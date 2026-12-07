# Proposal: Melhoria de Gestão — Projetos, Dashboard e Relatório PDF

## Why

Uma nova auditoria técnica sobre a aplicação modularizada ([QaGovernance.py](../../../QaGovernance.py), `app/ui/`, `app/services/`, `app/repositories/` e `migrations/`) revelou lacunas importantes de usabilidade gerencial, visibilidade do estado atual dos ciclos/projetos e legibilidade de textos longos:

1. **Gestão de Projetos/Ciclos limitada (`sidebar.py`, `cycles_repo.py`):** O modelo atual de `execucoes` armazena apenas `id`, `user_id`, `titulo` e `data`, sem agrupamento por projeto, status de ciclo de vida, descrição ou edição/arquivamento. O seletor lateral lista ciclos em ordem crescente (mais antigos primeiro), sem busca/filtro, cortando títulos longos na barra estreita, e `clone_cycle` não replica os vínculos N:N (`criterio_caso_vinculos`).
2. **Dashboard sem visão executiva do estado atual e com gráficos pouco legíveis (`dashboard.py`, `charts.py`):** A aba Dashboard exibe apenas 4 gráficos simples sem cartões de KPI (taxa de execução, taxa de aprovação, cobertura de critérios N:N, bugs abertos/críticos ou semáforo de prontidão), ignora `df_c`, `links` e `evidences`, não agrupa contagens antes de gerar gráficos de barras (criando barras empilhadas linha a linha) e sofre com sobreposição/corte de rótulos quando módulos ou títulos são longos.
3. **PDF com truncamentos, sobreposições e omissões (`pdf_report.py`, `export.py`):** O relatório PDF trunca descrições de critérios em 57 caracteres (`desc[:57]...`), usa células fixas de linha única (`pdf.cell`) que invadem colunas vizinhas quando `Funcionalidade` ou campos de critério são longos, posiciona a data da capa em `y=250` fixo (colidindo com títulos longos de projeto), insere gráficos e imagens de evidência sem verificar altura restante ou proporção vertical (causando corte/estouro de página), omite completamente a seção de defeitos (`df_bugs`) e a cobertura de critérios, e não possui rodapé com paginação.
4. **Legibilidade de textos longos nas abas operacionais (`criteria.py`, `execution.py`):** A Execução Rápida renderiza passos com `st.text` (sem quebra automática de linha) e trunca descrições de critérios vinculados (`[:50]`), enquanto a aba Critérios carece de filtros rápidos por módulo, status e texto.

## What Changes

- **Gestão de Projetos e Ciclos de Execução (`auth-and-cycles`):**
  - Enriquecer `execucoes` com metadados opcionais e retrocompatíveis (`projeto`, `status_ciclo`, `descricao`) via migração SQL idempotente e fallback seguro para esquemas antigos.
  - Permitir editar metadados do ciclo ativo (título, projeto, status do ciclo de vida, descrição), filtrar/buscar ciclos na barra lateral (incluindo exibição de ativos vs arquivados e ordenação mais recente primeiro) e exibir cabeçalho contextual legível com quebra de linha para títulos longos.
  - Preservar os vínculos N:N (`criterio_caso_vinculos`) ao clonar um ciclo anterior (`clone_cycle`), com opção controlada junto aos critérios e casos clonados.
- **Aprimoramento do Dashboard e Visão Clara do Estado Atual (`qa-dashboard`):**
  - Introduzir painel executivo de **Estado Atual do Ciclo** com faixa de identificação legível (título completo, projeto, status, data e indicador de prontidão/saúde de QA), cartões de KPIs (casos totais, % executado, % OK, falhas/bloqueios, cobertura de critérios N:N e bugs abertos/críticos) e tabela consolidada de saúde por módulo e bloqueios pendentes.
  - Adicionar seção de **Visão Geral de Projetos/Ciclos** no Dashboard para acompanhar rapidamente status e contexto dos ciclos acessíveis sem precisar alternar um a um.
  - Refatorar `app/services/charts.py` para agregar dados antes da plotagem, normalizar valores vazios/NaN (`"Sem Módulo"`, `"Não Informado"`), usar orientação horizontal ou rótulos quebrados/abreviados com texto completo no tooltip/hover quando módulos tiverem nomes longos ou em grande quantidade, e aplicar cores semânticas consistentes.
- **Aprimoramento do PDF Executivo e Legibilidade (`evidence-and-pdf-reporting`):**
  - Atualizar `gerar_pdf_completo` (de forma retrocompatível) para receber `df_bugs`, `links` e metadados opcionais do ciclo (`cycle_meta`).
  - Eliminar truncamentos e colisões: substituir células fixas por tabelas/células multi-linha (`fpdf2` `table()` / `multi_cell` com repetição de cabeçalho), quebrar tokens contínuos longos (URLs, identificadores `snake_case`/códigos), calcular posição dinâmica na capa sem sobreposição, adicionar rodapé com paginação (`Página X de Y`) e higienizar o nome do arquivo baixado (`QA_{slug}.pdf`).
  - Garantir layout seguro para gráficos e evidências verificando altura disponível (`y`) e escalando imagens pela largura e altura máximas preservando proporção, com legenda de arquivo/data.
  - Incluir no PDF: KPIs do Sumário Executivo (com % por status e totais), cobertura de critérios N:N na tabela de Critérios (sem cortar descrição), seção dedicada de Defeitos (Bugs) e vínculos de critérios no detalhamento dos testes.
- **Legibilidade e Filtros nas Abas de Critérios e Execução (`acceptance-criteria`, `test-execution`):**
  - Substituir `st.text` por blocos markdown/expansíveis com quebra automática de linha para títulos, passos e resultados esperados longos na Execução Rápida, exibir prévia legível sem cortes abruptos em seletores e adicionar filtros (módulo, status, prioridade e busca textual) na aba Critérios.

## Capabilities

### New Capabilities
<!-- Nenhuma capacidade isolada de domínio precisa ser criada fora da organização existente; os aprimoramentos estendem de forma coesa as capacidades já especificadas em openspec/specs/. -->

### Modified Capabilities
- `auth-and-cycles`: Metadados de projeto e ciclo de vida (`projeto`, `status_ciclo`, `descricao`), edição/arquivamento de ciclos, filtro/busca e ordenação recente na barra lateral, e clonagem de vínculos N:N.
- `qa-dashboard`: Visão executiva clara do estado atual (indicador de prontidão, KPIs de testes/cobertura/bugs, tabela de saúde por módulo e bloqueios), visão geral de ciclos/projetos e gráficos legíveis com títulos/rótulos longos.
- `evidence-and-pdf-reporting`: PDF completo com metadados do projeto, KPIs executivos, bugs e rastreabilidade N:N, renderização multi-linha sem truncamento ou sobreposição para textos longos, dimensionamento proporcional de imagens/gráficos, rodapé paginado e sanitização do nome do arquivo exportado.
- `acceptance-criteria`: Filtros operacionais (módulo, status, prioridade, busca) e visualização clara de textos longos na aba Critérios.
- `test-execution`: Exibição com quebra de linha para títulos, passos, resultados esperados e descrições longas na Execução Rápida sem corte ou rolagem horizontal forçada.

## Impact

- **Banco de Dados (`migrations/`):** Novo script SQL idempotente (ex.: `migrations/002_ciclos_gestao_metadados.sql`) adicionando colunas opcionais `projeto`, `status_ciclo` e `descricao` na tabela `execucoes`, mantendo compatibilidade retroativa caso a migração ainda não tenha sido aplicada no Supabase.
- **Camada de Domínio e Serviços (`app/config.py`, `app/services/qa_logic.py`, `app/services/charts.py`, `app/services/pdf_report.py`):** Novas funções puras para cálculo de prontidão/KPIs/resumo por módulo, quebra/sanitização de textos longos para PDF/gráficos, agregação de gráficos e renderização PDF resiliente.
- **Repositórios (`app/repositories/cycles_repo.py`):** Atualização de `list_cycles`, `create_cycle`, `update_cycle` e `clone_cycle` (incluindo cópia de `criterio_caso_vinculos` e fallback sem falha se colunas novas ainda não existirem).
- **Interface Streamlit (`QaGovernance.py`, `app/ui/sidebar.py`, `app/ui/tabs/*.py`):** Atualização das assinaturas de `render_dashboard_tab` e `render_export_tab`, aprimoramentos na barra lateral, Dashboard, Critérios e Execução.
- **Testes (`tests/`):** Expansão da suíte `./venv/bin/pytest` cobrindo textos/títulos longos no PDF e gráficos, cálculo de estado atual/KPIs, gestão/edição de ciclos e clonagem de vínculos.
