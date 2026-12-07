# Spec Delta — `evidence-and-pdf-reporting` (`refinamento-ui-rastreabilidade-evidencias`)

## MODIFIED Requirements

### Requirement: Aba dedicada de consulta e visualização ampliada de evidências
O sistema MUST disponibilizar uma aba dedicada `"Evidências"` para consultar anexos do ciclo ativo com filtros por caso de teste (`test_id`) e status de execução do caso, preservar o contexto selecionado via Execução Rápida sem sobrescrever filtros manuais quando não houver contexto pendente, atualizar a listagem imediatamente após novos uploads, exibir visualização ampliada segura com download sem prefixo duplicado e tratar de forma resiliente anexos antigos inválidos ou inacessíveis.

#### Scenario: Consulta contextual preservando ciclo e caso vindos da Execução Rápida
- **WHEN** o usuário navega a partir da Execução Rápida de `CT-002` no ciclo ativo para a aba `"Evidências"`
- **THEN** a aba `"Evidências"` inicializa filtrada pelo `exec_id` ativo e com o caso `CT-002` pré-selecionado, exibindo seus anexos em visualização ampliada e opção de acesso/download seguro

#### Scenario: Filtro por caso de teste e status na aba Evidências
- **WHEN** o usuário altera os filtros de caso de teste ou status de execução na aba `"Evidências"`
- **THEN** a listagem exibe somente as evidências pertencentes aos casos que atendem aos filtros selecionados, atualizando a contagem exibida, sem ser sobrescrita por navegações normais entre abas

#### Scenario: Atualização imediata e nome limpo no download na aba Evidências
- **WHEN** o usuário envia uma nova evidência na aba `"Evidências"` cujo arquivo já possui prefixo `CT-002_`
- **THEN** a aba recarrega exibindo o novo anexo na listagem e disponibiliza o botão de download sem duplicar o prefixo `CT-002_` no nome do arquivo

#### Scenario: Tratamento resiliente de evidência antiga inválida ou indisponível
- **WHEN** a aba `"Evidências"` carrega um anexo legado cujo download falha, cujo MIME type não é `image/png`/`image/jpeg` ou cuja decodificação via Pillow falha
- **THEN** o sistema exibe aviso claro indicando que o arquivo legado está corrompido, incompatível ou indisponível sem quebrar a renderização dos demais anexos nem a aplicação

### Requirement: Invalidação de cache do PDF ao alterar vínculos ou evidências
O sistema MUST invalidar o cache em sessão do relatório PDF do ciclo ativo sempre que vínculos entre critérios e casos de teste, critérios, casos de teste (incluindo criação rápida/vazia e clonagem para o ciclo ativo) ou registros de evidências forem modificados no ciclo.

#### Scenario: Invalidação após alteração de vínculos N:N
- **WHEN** o usuário associa ou remove vínculos entre critérios e casos de teste no ciclo ativo após já ter gerado um PDF em sessão
- **THEN** o cache em sessão do PDF do ciclo ativo é limpo para evitar download de relatório desatualizado

#### Scenario: Invalidação após novo upload ou alteração de evidências
- **WHEN** uma nova evidência é vinculada ao ciclo ativo por qualquer aba com upload habilitado
- **THEN** o cache em sessão do PDF do ciclo ativo é invalidado automaticamente

#### Scenario: Invalidação após criação ou clonagem de critérios e casos no ciclo ativo
- **WHEN** o usuário cria um critério ou caso de teste (vazio ou via template rápido) ou clona casos de teste tendo o ciclo ativo como destino
- **THEN** o cache em sessão do PDF do ciclo ativo é invalidado automaticamente
