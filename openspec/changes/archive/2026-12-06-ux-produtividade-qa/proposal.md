# Proposal: Melhoria de UX e Produtividade no QA Governance (`ux-produtividade-qa`)

## Why

Atualmente, o fluxo diário de QA nas abas **Critérios** ([criteria.py](../../../app/ui/tabs/criteria.py)), **Execução** ([execution.py](../../../app/ui/tabs/execution.py)), **Exportar** ([export.py](../../../app/ui/tabs/export.py)) e na barra lateral ([sidebar.py](../../../app/ui/sidebar.py)) exige criação unitária de linhas vazias (`➕ Novo Critério` / `➕ Novo Caso de Teste`), edição manual célula a célula sem filtros ou preenchimento assistido, e não oferece clonagem de casos/ciclos nem importação em lote. Além disso, anexar evidências obriga o usuário a sair da aba de execução para a aba de exportação, e o upload valida apenas extensão no componente Streamlit, sem verificar assinatura/MIME real dos bytes antes do envio ao Supabase Storage.

## What Changes

- **Criação rápida com templates e preenchimento inteligente (`acceptance-criteria`, `test-execution`):**
  - Adicionar criação guiada por templates reutilizáveis (ex.: Login/Autenticação, CRUD/Formulário, API/Integração, Regressão) e preenchimento inteligente sugerindo valores recorrentes do ciclo (última `Funcionalidade`, `Tipo`, `Prioridade` e `Responsavel` utilizados) com feedback visual claro (ID criado, resumo e destaque).
- **Clonagem de casos de teste e de execuções/ciclos (`test-execution`, `auth-and-cycles`):**
  - Permitir duplicar um ou mais casos de teste dentro do ciclo ativo (gerando próximo `CT-XXX`) ou copiá-los para outro ciclo acessível, com opção de preservar ou resetar `Status` (`"Pendente"`) e `Observacao` (`""`).
  - Permitir clonar um ciclo de execução anterior na barra lateral para criar uma nova sprint/execução já populada com seus critérios e casos de teste, com controle explícito sobre reset de status/observações e tratamento de evidências (não copiar vínculos de evidências por padrão, evitando apontamentos cruzados ou duplicação involuntária no Storage).
- **Importação em lote (`acceptance-criteria`, `test-execution`):**
  - Suportar importação em massa de critérios de aceite e casos de teste a partir de **CSV**, **JSON** e **planilha Excel (`.xlsx`)**, com pré-visualização interativa das linhas interpretadas, validação prévia de colunas/campos obrigatórios (`ID` ou geração automática de `CA-XXX`/`CT-XXX`), relatório por linha de erros/avisos e estratégia explícita para IDs duplicados (`Ignorar duplicados`, `Atualizar existentes` ou `Gerar novos IDs`).
- **Fluxo ágil de execução e upload seguro de evidências (`test-execution`, `evidence-and-pdf-reporting`):**
  - Incluir filtros práticos na aba **Execução** (busca textual, módulo/`Funcionalidade` e `Status`), ações rápidas de troca de status / registro direto de observações (sem exigir edição em grade quando executando um caso focado, mantendo a grade sincronizada e segura ao salvar) e atalho para registrar bug a partir de uma falha.
  - Disponibilizar upload rápido de evidência diretamente na aba **Execução** (mantendo também na aba **Exportar**) e reforçar `upload_and_link_evidence` / serviço de validação para checar assinatura binária da imagem, MIME type real (`image/png`, `image/jpeg`) e limite máximo de tamanho **antes** de enviar ao Supabase Storage.
- **Compatibilidade garantida:**
  - Manter total compatibilidade com **Python 3.13**, **Streamlit**, **Plotly (`>=5.24.0,<6.0.0`) + `kaleido==0.2.1`**, **fpdf2** e **Supabase**, preservando intacta a geração de relatórios executivos em PDF e sua degradação graciosa.

## Capabilities

### New Capabilities

<!-- Nenhuma nova capability isolada é necessária; todas as evoluções ampliam contratos existentes de forma coesa. -->

### Modified Capabilities

- `acceptance-criteria`: Criação rápida com templates e autopreenchimento contextual, além de importação em lote (CSV/JSON/XLSX) com pré-visualização e resolução de duplicidades.
- `test-execution`: Criação rápida com templates, clonagem de casos de teste (mesmo ciclo ou entre ciclos), importação em lote, filtros práticos na execução, troca rápida de status, registro direto de observações/falhas e upload direto de evidências na aba Execução.
- `auth-and-cycles`: Clonagem de ciclo/execução anterior com cópia de critérios e casos de teste e opções explícitas para reset de status, observações e evidências.
- `evidence-and-pdf-reporting`: Validação pré-upload de integridade de imagem, assinatura binária/MIME type real e limite de tamanho antes do envio ao Supabase Storage, preservando a geração de PDF via `kaleido==0.2.1`.

## Impact

- **Dependências (`requirements.txt`):** Avaliação de inclusão de `openpyxl` (para leitura de planilhas `.xlsx`; CSV e JSON utilizam bibliotecas já presentes). Demais versões (`plotly>=5.24.0,<6.0.0`, `kaleido==0.2.1`, `streamlit`, `pandas`, `fpdf2`, `supabase`, `requests`) permanecem compatíveis com Python 3.12 e 3.13.
- **Módulos Python afetados (somente após aprovação):**
  - [app/config.py](../../../app/config.py): catálogo de templates de critérios/testes, limites e MIME types de evidência.
  - [app/services/qa_logic.py](../../../app/services/qa_logic.py) e novo módulo de serviço (ex.: `app/services/importers.py` / `app/services/media_validation.py`): parsing/validação em lote, clonagem pura, autopreenchimento e validação de imagens.
  - [app/repositories/cycles_repo.py](../../../app/repositories/cycles_repo.py), [app/repositories/criteria_repo.py](../../../app/repositories/criteria_repo.py), [app/repositories/tests_repo.py](../../../app/repositories/tests_repo.py), [app/repositories/evidence_repo.py](../../../app/repositories/evidence_repo.py): criação com atributos iniciais, operações em lote, clonagem de ciclo/testes e validação pré-upload.
  - [app/ui/sidebar.py](../../../app/ui/sidebar.py), [app/ui/tabs/criteria.py](../../../app/ui/tabs/criteria.py), [app/ui/tabs/execution.py](../../../app/ui/tabs/execution.py), [app/ui/tabs/export.py](../../../app/ui/tabs/export.py): novos fluxos de UX preservando layout limpo e idioma português.
- **Testes:** Expansão de [tests/test_qa_logic.py](../../../tests/test_qa_logic.py), [tests/test_supabase_and_repos.py](../../../tests/test_supabase_and_repos.py) e [tests/test_pdf_and_ui.py](../../../tests/test_pdf_and_ui.py) via `./venv/bin/pytest -v`.
- **Restrição SDD:** Nenhum arquivo `.py`, `requirements.txt` ou teste será modificado antes da aprovação explícita desta especificação.
