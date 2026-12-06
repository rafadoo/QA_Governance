# Gestão de Critérios de Aceite

## Purpose

Gerencia os critérios de aceite vinculados ao ciclo de execução ativo, permitindo criação incremental com identificadores sequenciais, edição tabular em massa e persistência na tabela `criterios`.

## Requirements

### Requirement: Carregamento de critérios do ciclo ativo
O sistema MUST consultar `crit_id`, `funcionalidade`, `descricao`, `tipo`, `prioridade`, `responsavel` e `status` da tabela `criterios` filtrados por `exec_id` com ordenação determinística, exibindo-os com cabeçalhos padronizados e tratando falhas de consulta ao Supabase com feedback visual ao usuário.

#### Scenario: Ciclo possui critérios cadastrados
- **WHEN** existem registros em `criterios` para o `exec_id` selecionado
- **THEN** o sistema popula o DataFrame `df_c` com os dados ordenados e colunas renomeadas

#### Scenario: Ciclo sem critérios cadastrados
- **WHEN** não existem registros em `criterios` para o `exec_id` selecionado
- **THEN** o sistema inicializa `df_c` vazio com as sete colunas esperadas

#### Scenario: Falha ao carregar critérios do Supabase
- **WHEN** ocorre exceção na consulta à tabela `criterios`
- **THEN** o sistema exibe mensagem de erro contextualizada sem quebrar a renderização das demais abas

### Requirement: Criação de novo critério com ID automático
O sistema MUST gerar o próximo `CA-XXX` considerando todos os IDs existentes no ciclo (sem depender apenas do último `id` físico ou de `except:` genérico), inserindo o registro com `status` `"Pendente"`, tratando erros de consulta/inserção e impedindo duplicidade de `crit_id`.

#### Scenario: Adição de critério em ciclo com registros existentes
- **WHEN** o maior critério no ciclo possui `crit_id` `"CA-004"` e o usuário clica em `"➕ Novo Critério"`
- **THEN** o sistema insere um registro com `crit_id` `"CA-005"`, `status` `"Pendente"` e recarrega a interface

#### Scenario: Adição do primeiro critério ou falha no parsing do último ID
- **WHEN** não há critérios com sufixo numérico válido no ciclo
- **THEN** o sistema utiliza `"CA-001"` como identificador padrão para o novo registro

#### Scenario: Geração segura quando há IDs não sequenciais ou removidos
- **WHEN** o último registro físico tem formato atípico mas existem critérios `CA-001` e `CA-002` no ciclo
- **THEN** o gerador calcula o maior sufixo numérico válido existente e produz `CA-003`

### Requirement: Edição tabular e sincronização de critérios
Ao acionar `"Salvar Critérios"` no editor tabular (`Status` e `Prioridade`), o sistema MUST sanitizar valores `NaN`/`None` para strings vazias ou padrões válidos, validar que nenhuma linha possui `ID` vazio ou duplicado e persistir apenas as diferenças ou realizar upsert seguro sem executar `delete` total antes da validação e gravação bem-sucedida.

#### Scenario: Salvamento das alterações em critérios
- **WHEN** o usuário edita linhas válidas na grade e clica em `"Salvar Critérios"`
- **THEN** as alterações são sincronizadas de forma segura no Supabase e a mensagem `"Sincronizado!"` é exibida

#### Scenario: Salvamento com células vazias adicionadas no editor dinâmico
- **WHEN** o usuário adiciona ou edita uma linha deixando colunas textuais em branco (`NaN`) e salva
- **THEN** os valores `NaN` são normalizados antes da serialização JSON e o salvamento conclui sem `ValueError`

#### Scenario: Falha parcial ou erro de rede ao salvar critérios
- **WHEN** ocorre erro durante a comunicação com o Supabase ao salvar critérios
- **THEN** os dados previamente persistidos no ciclo não são perdidos e uma mensagem de erro é exibida
