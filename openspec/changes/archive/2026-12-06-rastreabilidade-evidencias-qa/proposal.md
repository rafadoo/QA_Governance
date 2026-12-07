# Proposal: Rastreabilidade N:N e Consulta Dedicada de Evidências (`rastreabilidade-evidencias-qa`)

## Why

Atualmente, os critérios de aceite ([criteria.py](../../../app/ui/tabs/criteria.py)) e os casos de teste ([execution.py](../../../app/ui/tabs/execution.py)) existem como listas independentes dentro de cada ciclo (`exec_id`), sem rastreabilidade formal entre o que foi especificado e o que foi testado ou coberto por execução. Além disso, durante a **Execução Rápida**, o analista consegue enviar novas evidências, mas não visualiza as evidências já vinculadas ao caso em foco nem dispõe de uma aba dedicada para consultar, filtrar e ampliar anexos preservando o contexto do caso e do ciclo.

## What Changes

- **Vínculo muitos-para-muitos (N:N) entre Critérios de Aceite e Casos de Teste (`acceptance-criteria`, `test-execution`):**
  - Criar migração SQL versionada em `migrations/` definindo a tabela `public.criterio_caso_vinculos` com escopo por `exec_id`, restrições `UNIQUE` compostas em `criterios(exec_id, crit_id)` e `casos_teste(exec_id, test_id)`, chaves estrangeiras compostas com `ON DELETE CASCADE`, restrição de unicidade `(exec_id, crit_id, test_id)`, índices de consulta e Row Level Security (RLS) habilitado.
  - Implementar repositório dedicado `app/repositories/links_repo.py` e funções puras em [qa_logic.py](../../../app/services/qa_logic.py) para consultar e sincronizar associações N:N (`crit_id` ↔ `test_id`), calcular cobertura e status derivado por critério e filtrar critérios ou casos de teste sem vínculo.
  - Expor na aba **Critérios** ([criteria.py](../../../app/ui/tabs/criteria.py)) indicadores de cobertura por critério (quantidade de casos vinculados e status consolidado da execução) e filtro rápido para critérios sem vínculo; e na aba **Execução** ([execution.py](../../../app/ui/tabs/execution.py)), associação múltipla de critérios na **Execução Rápida** e filtro rápido para casos de teste sem critério vinculado.
- **Consulta de Evidências da Execução Rápida em Aba Dedicada (`test-execution`, `evidence-and-pdf-reporting`):**
  - Listar na **Execução Rápida** ([execution.py](../../../app/ui/tabs/execution.py)) as evidências já vinculadas ao `test_id` em foco e oferecer ação direta para abri-las na nova aba **Evidências**, preservando `exec_id` e `test_id` em `st.session_state`.
  - Criar a aba dedicada **Evidências** (integrada em [QaGovernance.py](../../../QaGovernance.py) via `st.tabs(..., key="main_tabs", on_change="rerun")`) permitindo consulta por caso de teste e status do caso, visualização ampliada segura, download/acesso aos anexos e validação via Pillow/MIME com degradação resiliente caso um anexo legado esteja corrompido ou inacessível.
- **Governança de Cache e Compatibilidade (`evidence-and-pdf-reporting`):**
  - Invalidar `st.session_state["pdf_final"]` do ciclo ativo sempre que vínculos (`criterio_caso_vinculos`) ou evidências forem alterados.
  - Preservar compatibilidade total com **Python 3.13**, **Streamlit**, `plotly>=5.24.0,<6.0.0`, `kaleido==0.2.1`, `fpdf2`, `openpyxl` e `Pillow`.

## Capabilities

### New Capabilities

<!-- Nenhuma nova capability isolada é necessária; os novos comportamentos ampliam de forma coesa as capabilities existentes. -->

### Modified Capabilities

- `acceptance-criteria`: Rastreabilidade N:N com casos de teste, exibição de cobertura e status consolidado por critério e filtro rápido para critérios sem vínculo.
- `test-execution`: Associação múltipla de critérios de aceite na Execução Rápida, filtro rápido para casos sem critério vinculado, listagem de evidências do caso em foco e navegação contextual para a aba Evidências.
- `evidence-and-pdf-reporting`: Nova aba dedicada de consulta e visualização ampliada de evidências por caso/status com validação segura via Pillow/MIME, tratamento resiliente de arquivos antigos inválidos e invalidação de cache de PDF ao alterar vínculos ou evidências.

## Impact

- **Banco de Dados (Supabase/PostgreSQL):** Novo script SQL em `migrations/` para criar `public.criterio_caso_vinculos`, constraints únicas compostas em `criterios` e `casos_teste`, índices e políticas RLS (aplicação manual/CLI no projeto Supabase antes do uso em produção).
- **Módulos Python afetados (somente após aprovação explícita):**
  - `app/repositories/links_repo.py` (novo): leitura e atualização de vínculos N:N no ciclo.
  - [app/repositories/evidence_repo.py](../../../app/repositories/evidence_repo.py): consulta enriquecida/segura de evidências e helper de carregamento/validação segura de conteúdo de imagem.
  - [app/services/qa_logic.py](../../../app/services/qa_logic.py): cálculo puro de cobertura/status por critério, filtragem de itens sem vínculo e normalização de vínculos.
  - [app/ui/tabs/criteria.py](../../../app/ui/tabs/criteria.py), [app/ui/tabs/execution.py](../../../app/ui/tabs/execution.py), nova aba `app/ui/tabs/evidences.py` e [QaGovernance.py](../../../QaGovernance.py): UI de rastreabilidade, navegação contextual para a aba **Evidências** e consulta ampliada.
  - [app/ui/components/evidence_uploader.py](../../../app/ui/components/evidence_uploader.py): reutilização do helper de invalidação de `pdf_final` e atualização automática da listagem de evidências.
- **Testes:** Expansão de [tests/test_qa_logic.py](../../../tests/test_qa_logic.py), [tests/test_supabase_and_repos.py](../../../tests/test_supabase_and_repos.py) e [tests/test_pdf_and_ui.py](../../../tests/test_pdf_and_ui.py) via `./venv/bin/pytest -v`.
- **Restrição SDD:** Nenhum arquivo `.py`, arquivo `.sql` em `migrations/` ou execução de testes será iniciado antes da aprovação explícita desta especificação.
