# Gestão de Bugs e Rastreio de Integração

## Purpose

Gerencia o ciclo de vida dos defeitos encontrados durante os testes de um ciclo/sprint, incluindo reporte de novos bugs, edição tabular e atualização automática do status de integração externa (Jira/Azure).

## Requirements

### Requirement: Cadastro de novo bug vinculado ao ciclo
O sistema MUST validar que `b_titulo` não está vazio antes de registrar o bug na tabela `bugs`, incluir opção `"Geral"` na lista de funcionalidades mesmo quando `df_t` possuir módulos cadastrados (filtrando valores `NaN`), inicializar `status` como `"Novo"` e `status_integracao` como `"Nao Integrado"`, e tratar falhas de inserção.

#### Scenario: Registro de defeito pelo formulário
- **WHEN** o usuário preenche os campos válidos do formulário `"form_bug"` e aciona `"Registrar Bug"`
- **THEN** o registro é inserido em `bugs` com `status` `"Novo"` e `status_integracao` `"Nao Integrado"`, `"Bug registrado com sucesso!"` é exibido e a página é recarregada

#### Scenario: Tentativa de registrar bug sem título
- **WHEN** o usuário envia `"Registrar Bug"` com título vazio ou apenas espaços
- **THEN** o sistema exibe aviso de campo obrigatório e não insere registro no Supabase

### Requirement: Listagem, edição tabular e estado vazio de bugs
O sistema MUST reutilizar o DataFrame `df_bugs` já carregado para o ciclo ativo (sem consulta duplicada), exibindo `st.data_editor` com edição de `funcionalidade`, `titulo`, `descricao`, `aplicacao`, `ambiente`, `prioridade`, `status` e `id_externo` (mantendo `status_integracao` desabilitado), tratando falhas e exibindo `"Nenhum bug reportado para este ciclo."` quando vazio.

#### Scenario: Ciclo sem bugs cadastrados
- **WHEN** não existem registros na tabela `bugs` para o `exec_id` ativo
- **THEN** o sistema exibe a mensagem informativa `"Nenhum bug reportado para este ciclo."` em vez do editor tabular

#### Scenario: Reaproveitamento da consulta de bugs no ciclo
- **WHEN** o ciclo ativo é carregado
- **THEN** a tabela `bugs` é consultada apenas uma vez por ciclo/renderização e compartilhada entre o Dashboard e a aba `"Bugs"`

### Requirement: Cálculo de status de integração e atualização de bugs
Ao acionar `"Salvar Alterações nos Bugs"`, o sistema MUST tratar valores `None` e `NaN` de `id_externo` (via `pd.isna`) para definir `status_integracao` como `"Nao Integrado"` quando ausente/vazio ou `"Integrado"` quando preenchido, persistir todos os campos editáveis incluindo `funcionalidade` e tratar erros de atualização por registro.

#### Scenario: Vínculo de identificador externo (Jira/Azure)
- **WHEN** o usuário preenche `id_externo` com valor não vazio e clica em `"Salvar Alterações nos Bugs"`
- **THEN** o registro é atualizado com `status_integracao` igual a `"Integrado"`, a mensagem `"Bugs atualizados!"` é exibida e a página é recarregada

#### Scenario: Remoção ou ausência de identificador externo
- **WHEN** `id_externo` está vazio ou `None` ao salvar
- **THEN** o sistema grava `status_integracao` como `"Nao Integrado"`

#### Scenario: Bug sem identificador externo representado como NaN
- **WHEN** `row["id_externo"]` possui valor `float("nan")` ao salvar alterações
- **THEN** `status_integracao` é gravado como `"Nao Integrado"` (e nunca `"Integrado"`)

#### Scenario: Edição do campo funcionalidade na grade de bugs
- **WHEN** o usuário altera a `funcionalidade` de um bug na grade e salva
- **THEN** o novo valor de `funcionalidade` é incluído no payload de atualização enviado ao Supabase
