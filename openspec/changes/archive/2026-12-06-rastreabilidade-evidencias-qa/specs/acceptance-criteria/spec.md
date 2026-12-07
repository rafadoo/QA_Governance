# Spec Delta — `acceptance-criteria` (`rastreabilidade-evidencias-qa`)

## ADDED Requirements

### Requirement: Rastreabilidade N:N entre critérios de aceite e casos de teste
O sistema MUST permitir associar múltiplos casos de teste a cada critério de aceite dentro do ciclo ativo (`exec_id`) por meio da tabela relacional `criterio_caso_vinculos`, preservando integridade referencial composta com exclusão em cascata e exibindo na aba Critérios os indicadores de cobertura e status consolidado de cada critério.

#### Scenario: Exibição de cobertura e status derivado por critério
- **WHEN** um critério `CA-001` possui casos de teste vinculados no ciclo ativo (`CT-001` com status `"OK"` e `CT-002` com status `"Falha"`)
- **THEN** a aba Critérios exibe a contagem de casos vinculados (`2`), os IDs associados e o indicador consolidado refletindo a falha vinculada (`"Falha"`)

#### Scenario: Cálculo de cobertura quando critério não possui casos vinculados
- **WHEN** um critério `CA-002` não possui nenhum caso de teste vinculado no ciclo ativo
- **THEN** o indicador de cobertura exibe `0` casos vinculados e sinaliza explicitamente ausência de cobertura (`"Sem Vínculo"`)

### Requirement: Filtro rápido e associação de casos na aba Critérios
O sistema MUST oferecer filtro rápido na aba Critérios para isolar critérios sem casos de teste vinculados e permitir consultar ou atualizar os vínculos de um critério selecionado sem apagar critérios existentes.

#### Scenario: Filtragem de critérios sem vínculo
- **WHEN** o usuário ativa o filtro `"Somente sem vínculo"` na aba Critérios
- **THEN** apenas os critérios do ciclo que não possuem registros em `criterio_caso_vinculos` são exibidos para triagem

#### Scenario: Associação múltipla de casos a partir de um critério
- **WHEN** o usuário seleciona um critério, escolhe múltiplos casos de teste do ciclo e confirma a atualização dos vínculos
- **THEN** os vínculos N:N do critério no ciclo são persistidos de forma idempotente, os indicadores de cobertura são recalculados e o cache de PDF do ciclo é invalidado
