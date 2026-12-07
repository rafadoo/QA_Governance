# Spec Delta — `acceptance-criteria` (`refinamento-ui-rastreabilidade-evidencias`)

## MODIFIED Requirements

### Requirement: Rastreabilidade N:N entre critérios de aceite e casos de teste
O sistema MUST permitir associar múltiplos casos de teste a cada critério de aceite dentro do ciclo ativo (`exec_id`) por meio da tabela relacional `criterio_caso_vinculos`, preservando integridade referencial composta com exclusão em cascata e exibindo na aba Critérios um resumo visível de cobertura/prontidão e os indicadores detalhados com status consolidado de cada critério, atualizados imediatamente após salvar a grade.

#### Scenario: Exibição de cobertura e status derivado por critério
- **WHEN** um critério `CA-001` possui casos de teste vinculados no ciclo ativo (`CT-001` com status `"OK"` e `CT-002` com status `"Falha"`)
- **THEN** a aba Critérios exibe a contagem de casos vinculados (`2`), os IDs associados e o indicador consolidado refletindo a falha vinculada (`"Falha"`)

#### Scenario: Cálculo de cobertura quando critério não possui casos vinculados
- **WHEN** um critério `CA-002` não possui nenhum caso de teste vinculado no ciclo ativo
- **THEN** o indicador de cobertura exibe `0` casos vinculados e sinaliza explicitamente ausência de cobertura (`"Sem Vínculo"`)

#### Scenario: Resumo visível de cobertura e atualização após salvar grade
- **WHEN** o usuário acessa a aba Critérios ou salva alterações na grade tabular (`"Salvar Critérios"`)
- **THEN** o resumo de cobertura e prontidão do ciclo permanece visível diretamente na aba e a tela recarrega imediatamente refletindo os critérios e vínculos atualizados

### Requirement: Filtro rápido e associação de casos na aba Critérios
O sistema MUST oferecer filtro rápido na aba Critérios para isolar critérios sem casos de teste vinculados e permitir consultar ou atualizar os vínculos de um critério selecionado sem apagar critérios existentes, sincronizando o seletor com alterações feitas em outra aba, importação ou edição tabular.

#### Scenario: Filtragem de critérios sem vínculo
- **WHEN** o usuário ativa o filtro `"Somente sem vínculo"` na aba Critérios
- **THEN** apenas os critérios do ciclo que não possuem registros em `criterio_caso_vinculos` são exibidos para triagem

#### Scenario: Associação múltipla de casos a partir de um critério
- **WHEN** o usuário seleciona um critério, escolhe múltiplos casos de teste do ciclo e confirma a atualização dos vínculos
- **THEN** os vínculos N:N do critério no ciclo são persistidos de forma idempotente, os indicadores de cobertura são recalculados e o cache de PDF do ciclo é invalidado

#### Scenario: Sincronização do seletor após vínculo alterado na aba Execução
- **WHEN** o usuário já visualizou o seletor de casos de `CA-001` na aba Critérios e posteriormente vincula ou remove um caso para `CA-001` na Execução Rápida (ou importa/clona casos)
- **THEN** ao retornar à aba Critérios o seletor de casos vinculados de `CA-001` reflete imediatamente o conjunto persistido no banco sem manter seleção obsoleta em sessão
