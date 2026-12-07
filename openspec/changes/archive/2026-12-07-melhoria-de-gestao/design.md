# Design: Melhoria de Gestão — Projetos, Dashboard e Relatório PDF

## Context

A aplicação já foi modularizada em `app/config.py`, `app/repositories/`, `app/services/` e `app/ui/`, mantendo `QaGovernance.py` como orquestrador principal. Contudo, conforme detalhado em `proposal.md`, a gestão de ciclos (`execucoes`), o Dashboard (`app/ui/tabs/dashboard.py` + `app/services/charts.py`), o motor de PDF (`app/services/pdf_report.py`) e os fluxos operacionais de `criteria.py`/`execution.py` apresentam limitações estruturais quando há múltiplos projetos/ciclos ou textos e títulos longos.

Restrições de arquitetura:
- Stack fixa: Python 3.12 (`./venv`), Streamlit 1.68.0, Pandas 3.1.2, Plotly 5.24.1 (`<6.0.0`), Kaleido 0.2.1, fpdf2 2.9.0, Pillow e Supabase SDK 2.34.1.
- Manter retrocompatibilidade de assinaturas públicas usadas pelos testes e tolerância caso migrações SQL opcionais ainda não tenham sido executadas no Supabase de produção.

## Goals / Non-Goals

**Goals:**
- Evoluir o ciclo (`execucoes`) para suportar contexto de projeto (`projeto`, `status_ciclo`, `descricao`), edição/arquivamento, filtragem na barra lateral e clonagem completa incluindo `criterio_caso_vinculos`.
- Transformar o Dashboard em um painel executivo claro do estado atual do ciclo (prontidão, KPIs, saúde por módulo, bloqueios e visão resumida dos projetos/ciclos) com gráficos agregados e legíveis para rótulos longos.
- Corrigir todas as falhas de legibilidade, truncamento e quebra de layout no PDF (`fpdf2`), incorporando cobertura de critérios, seção de bugs, capa dinâmica, rodapé paginado e dimensionamento proporcional de gráficos e evidências.
- Melhorar a leitura de textos longos e filtragem nas abas `Critérios` e `Execução`.

**Non-Goals:**
- Criar uma nova tabela separada `projetos` com RBAC complexo multi-tenant nesta etapa (o agrupamento é atendido por metadados na tabela `execucoes` com baixo impacto).
- Alterar o fluxo de autenticação de usuários (`usuarios`) ou o armazenamento de evidências no Supabase Storage.
- Substituir `fpdf2` ou `plotly`/`kaleido` por outras bibliotecas externas.

## Decisions

### 1. Metadados de Projeto/Ciclo na tabela `execucoes` com fallback retrocompatível
- **Decisão:** Adicionar as colunas `projeto` (`text`), `status_ciclo` (`text`, padrão `'Em Andamento'`) e `descricao` (`text`) à tabela `public.execucoes` via script idempotente `migrations/002_ciclos_gestao_metadados.sql`. No repositório `app/repositories/cycles_repo.py`, manter fallback defensivo: ao inserir ou atualizar com essas colunas, se o Supabase retornar erro de coluna inexistente (`42703` / `PGRST204`), repetir a operação apenas com os campos básicos e sinalizar aviso não bloqueante na UI.
- **Alternativa considerada:** Criar tabela `projetos` separada com FK `projeto_id` em `execucoes`. Descartada porque exigiria migração obrigatória de dados existentes, quebraria ambientes sem migração imediata e aumentaria a complexidade de seleção na barra lateral.
- **Clonagem N:N:** `clone_cycle` passará a copiar também `criterio_caso_vinculos` do ciclo de origem para o novo `exec_id`, reutilizando o mapeamento de IDs clonados e mantendo limpeza compensatória em caso de falha parcial.

### 2. Cálculo centralizado de Estado Atual e Prontidão em `app/services/qa_logic.py`
- **Decisão:** Centralizar em funções puras de `qa_logic.py` o cálculo de indicadores executivos (`compute_cycle_health_summary`) e o resumo consolidado por módulo (`build_module_health_df`), compartilhados entre o Dashboard e o gerador de PDF para garantir consistência numérica entre tela e relatório exportado.
- **Regras de prontidão:**
  - `"Sem Execução"`: 0 casos de teste ou 0 casos executados (todos `"Pendente"`/`"N/A"` sem `"OK"`/`"Falha"`/`"Bloqueado"`).
  - `"Com Bloqueios / Atenção"`: existência de ao menos um caso `"Falha"` ou `"Bloqueado"`, ou bug aberto de prioridade `"Alta"`/`"Critica"`.
  - `"Em Andamento"`: sem falhas/bloqueios nem bugs críticos abertos, porém com casos `"Pendente"` ou `"Em Execucao"`.
  - `"Apto para Liberação"`: ao menos um caso `"OK"`, todos os demais `"OK"` ou `"N/A"`, zero casos `"Falha"`/`"Bloqueado"` e zero bugs críticos abertos.
- **Alternativa considerada:** Calcular métricas diretamente dentro de `dashboard.py` e duplicar no `pdf_report.py`. Descartada por duplicação de regra de negócio e risco de divergência entre Dashboard e PDF.

### 3. Agregação e layout adaptativo de gráficos em `app/services/charts.py`
- **Decisão:** Pré-agregar os DataFrames (`groupby` por `Funcionalidade`/`Status`, `prioridade`, `status`/`status_integracao`) antes de construir os gráficos Plotly, normalizando valores vazios/`NaN` para rótulos explícitos (`"Sem Módulo"`, `"Pendente"`, `"Não Informada"`).
- **Legibilidade de rótulos longos:**
  - Introduzir helper puro para quebrar/abreviar rótulos longos de eixo (`<= 24` chars por linha, máx. 2 linhas com `<br>` ou `…`), mantendo o nome completo em `customdata` e `hovertemplate`.
  - No gráfico `"Módulos"`, quando houver mais de 5 módulos ou algum nome de módulo exceder 18 caracteres, alternar automaticamente para barras horizontais (`orientation="h"`) com altura proporcional à quantidade de módulos, evitando sobreposição de textos no eixo X tanto na web quanto na exportação PNG via Kaleido (`width=920`, margens explícitas e legenda horizontal).
- **Alternativa considerada:** Apenas rotacionar rótulos em 45°/90° no eixo X. Descartada porque em barras verticais nomes com 50+ caracteres continuam sendo cortados na margem inferior das imagens Kaleido.

### 4. Renderização resiliente de textos longos, tabelas, bugs e imagens no `pdf_report.py`
- **Decisão:**
  - **Capa e Cabeçalho/Rodapé:** Substituir `set_y(250)` fixo por fluxo vertical relativo na capa (`multi_cell` para título/projeto/descrição + bloco resumo de estado atual + carimbo de data ao final da página somente se houver espaço). Ajustar `header()` para usar `self.l_margin` e `self.w - self.r_margin`, e implementar `footer()` com `alias_nb_pages()` exibindo `Página {nb}/{total}`.
  - **Quebra segura de tokens longos:** Criar helper `safe_pdf_text` que normaliza texto e insere quebras suaves em palavras contínuas maiores que ~42 caracteres (ex.: URLs, hashes, identificadores `snake_case`) para evitar exceções ou estouro horizontal em células `fpdf2`.
  - **Tabelas multi-linha (`fpdf2.table()`):** Utilizar `pdf.table()` (nativo no `fpdf2 2.9.0`) com `repeat_headings=1` e larguras proporcionais para Sumário de Status, Critérios de Aceite (exibindo descrição completa e cobertura N:N sem truncamento `[:57]`) e Defeitos (`df_bugs`).
  - **Detalhamento dos Casos:** Renderizar o par `MÓDULO` e `STATUS` em uma mini-tabela de 2 colunas (65% / 35%) com quebra automática em vez de `pdf.cell(...)` fixo, garantindo zero sobreposição mesmo com módulos longos; exibir critérios vinculados (`links`) e proteger contra título órfão no fim da página.
  - **Gráficos e Evidências:** Antes de inserir gráfico ou imagem, calcular altura disponível (`pdf.h - pdf.b_margin - pdf.get_y()`). Para evidências, ler as dimensões reais com Pillow (`Image.open`) para calcular largura e altura proporcionais respeitando `max_w=140` e `max_h` disponível na página (quebrando página antes se o espaço útil for insuficiente) e renderizar legenda com nome do arquivo e data.
  - **Compatibilidade de assinatura:** `gerar_pdf_completo` manterá todos os parâmetros atuais na mesma ordem e aceitará `df_bugs=None`, `links=None` e `cycle_meta=None` como opcionais com default `None`.

### 5. Consistência e legibilidade nas abas `Critérios`, `Execução` e `Exportar`
- **Decisão:**
  - `QaGovernance.py` passará `df_c`, `links`, `evidences`, `df_bugs`, `active_cycle_meta` e `df_execs` para o Dashboard, e `df_bugs`, `links` e `active_cycle_meta` para a aba Exportar.
  - Em `criteria.py`, adicionar filtros por módulo, status, prioridade e busca textual (além de `"Somente sem vínculo"`) com mesclagem segura de edições (`merge_filtered_edits` reutilizando o padrão de `execution.py`) para não perder linhas ocultas ao salvar.
  - Em `execution.py`, substituir `st.text(cur_passos)` por `st.markdown` em container com borda para que passos e resultados esperados longos quebrem linha naturalmente, e exibir o texto completo do critério vinculado em tooltip/caption legível.
  - Em `export.py`, usar `sanitize_filename(ciclo_ativo)` limitado a 60 caracteres no `file_name` do botão `"Baixar PDF"`.

## Risks / Trade-offs

- **[Migração `002` não executada no Supabase do usuário]** → O fallback em `cycles_repo.py` detecta colunas ausentes (`projeto`, `status_ciclo`, `descricao`) e opera com as colunas básicas sem interromper criação/listagem de ciclos, exibindo orientação para aplicar o script SQL.
- **[Dependência de `fpdf2.table()` com tokens Unicode/emojis e textos gigantes]** → O pré-processamento com `safe_pdf_text` (quebra de tokens longos + fonte `DejaVu` UTF-8) e testes dedicados com títulos/descrições de 500+ caracteres e URLs contínuas garantem estabilidade da renderização.
- **[Alteração de assinaturas de `render_dashboard_tab` e `render_export_tab`]** → Manter os novos parâmetros com valores padrão (`None`) preserva compatibilidade com qualquer teste existente que invoque apenas os parâmetros antigos.

## Migration Plan

1. Disponibilizar `migrations/002_ciclos_gestao_metadados.sql` idempotente para execução opcional no SQL Editor do Supabase (`ALTER TABLE public.execucoes ADD COLUMN IF NOT EXISTS ...`).
2. Como as novas colunas têm valores padrão e o código possui fallback para esquemas sem a migração, o deploy da aplicação funciona imediatamente antes ou depois da execução do SQL.
3. Nenhuma remoção de tabela ou coluna é realizada; rollback é trivial revertendo o commit de código sem impacto destrutivo nos dados.
