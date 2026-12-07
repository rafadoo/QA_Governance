# Proposal: Refinamento de Estado e Sincronização na UI de Rastreabilidade e Evidências (`refinamento-ui-rastreabilidade-evidencias`)

## Why

A revisão do front-end em `app/ui/` identificou dessincronizações de `st.session_state` e lacunas de atualização pós-mutação nos fluxos de rastreabilidade N:N e evidências. Em particular, widgets com `key` persistente (`st.multiselect` de vínculos entre abas, `Status`/`Observacao` na Execução Rápida) mantêm valores obsoletos quando os dados do ciclo mudam em outra aba, grade tabular ou importação; além disso, uploads de evidências, salvamentos em grade e criações/clonagens no ciclo ativo não atualizam de imediato a listagem ou deixam de invalidar `st.session_state["pdf_final"]`.

## What Changes

- **Sincronização reativa de widgets com o estado persistido (`acceptance-criteria`, `test-execution`):**
  - Sincronizar os seletores `st.multiselect` de vínculos N:N nas abas **Critérios** e **Execução Rápida** quando o conjunto de vínculos vindo do ciclo mudar (por alteração na outra aba, importação ou exclusão/renomeação em grade), impedindo que seleções antigas em sessão sobrescrevam vínculos recém-salvos.
  - Sincronizar `Status` e `Observacao` na **Execução Rápida** quando o caso em foco for modificado pela grade (`Salvar Execução`) ou por importação em lote (`overwrite`).
- **Atualização imediata pós-mutação e clareza de prontidão (`acceptance-criteria`, `test-execution`, `evidence-and-pdf-reporting`):**
  - Disparo consistente de `st.rerun()` (com mensagem flash em sessão) após `"Salvar Critérios"`, `"Salvar Execução"` e upload de evidências (`render_evidence_uploader`), garantindo que indicadores de cobertura, Execução Rápida, Dashboard e aba `"Evidências"` reflitam imediatamente os novos dados.
  - Exibição direta de indicadores resumidos de cobertura/prontidão (critérios vinculados, sem vínculo e prontos/com falha) na aba **Critérios**, sem depender da abertura do expander de vínculos.
  - Passagem explícita de `available_cycles` em `QaGovernance.py` para `render_execution_tab`, nome de arquivo sem prefixo `CT-XXX_` duplicado no download em **Evidências** e chave estável por item de evidência.
- **Invalidação abrangente de cache do PDF (`evidence-and-pdf-reporting`):**
  - Invalidar `st.session_state["pdf_final"]` também ao criar critérios (`➕ Novo Critério` / Criação Rápida), criar casos de teste (`➕ Novo Caso de Teste` / Criação Rápida) e clonar casos para o ciclo ativo (`dest_exec_id == exec_id`).

## Capabilities

### New Capabilities

<!-- Nenhuma nova capability isolada é necessária; os refinamentos corrigem e completam contratos existentes. -->

### Modified Capabilities

- `acceptance-criteria`: Sincronização imediata do seletor de casos vinculados entre abas, refresh automático após salvamento da grade, resumo visível de cobertura/prontidão e invalidação de cache de PDF na criação de critérios.
- `test-execution`: Sincronização imediata de critérios vinculados, status e observação na Execução Rápida após mutações externas/em grade, atualização imediata da lista de evidências após upload e invalidação de PDF na criação/clonagem de casos no ciclo ativo.
- `evidence-and-pdf-reporting`: Atualização imediata da listagem na aba Evidências após novo upload, download seguro com nome sanitizado sem prefixo duplicado e invalidação completa do cache de PDF em todas as mutações do ciclo.

## Impact

- **Módulos afetados (somente após aprovação explícita):**
  - [QaGovernance.py](../../../QaGovernance.py): passagem explícita de `available_cycles` para `render_execution_tab`.
  - [app/ui/components/evidence_uploader.py](../../../app/ui/components/evidence_uploader.py): flash message e `st.rerun()` após upload concluído com sucesso.
  - [app/ui/tabs/criteria.py](../../../app/ui/tabs/criteria.py): resumo visível de cobertura/prontidão, sincronização de estado do `multiselect` de vínculos, `st.rerun()` + flash em `"Salvar Critérios"` e invalidação de `pdf_final` na criação de critérios.
  - [app/ui/tabs/execution.py](../../../app/ui/tabs/execution.py): sincronização de estado de `quick_crits`, `quick_status` e `quick_obs`, `st.rerun()` + flash em `"Salvar Execução"`, exibição do flash de upload em Execução Rápida e invalidação de `pdf_final` na criação/clonagem para o ciclo ativo.
  - [app/ui/tabs/evidences.py](../../../app/ui/tabs/evidences.py): exibição de flash pós-upload, ajuste do `file_name` sem prefixo duplicado no `st.download_button` e chave estável por registro de evidência.
- **Testes:** Expansão de [tests/test_pdf_and_ui.py](../../../tests/test_pdf_and_ui.py) validando via `AppTest` a sincronização entre abas, atualização imediata pós-upload/salvamento e invalidação de `pdf_final`, preservando compatibilidade com Python 3.13, Streamlit, `plotly<6`, `kaleido==0.2.1` e `fpdf2`.
