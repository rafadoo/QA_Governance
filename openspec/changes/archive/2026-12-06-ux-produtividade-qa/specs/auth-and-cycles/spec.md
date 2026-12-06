# Spec Delta — `auth-and-cycles` (`ux-produtividade-qa`)

## ADDED Requirements

### Requirement: Clonagem de ciclo de execução anterior
O sistema MUST permitir clonar um ciclo de execução acessível pelo usuário para criar um novo ciclo com título validado, copiando seus critérios de aceite e casos de teste, com opção explícita para resetar `Status` para `"Pendente"` e limpar `Observacao` ou preservar o estado de execução, mantendo evidências desvinculadas por padrão.

#### Scenario: Clonagem de ciclo com reset de execução para nova sprint
- **WHEN** o usuário seleciona um ciclo de origem, informa um título válido para o novo ciclo e aciona a clonagem com reset de status habilitado
- **THEN** um novo ciclo é criado em `execucoes`, todos os critérios e casos de teste do ciclo de origem são copiados para o novo `exec_id` com `Status` `"Pendente"` e `Observacao` vazia, e nenhuma evidência antiga é vinculada

#### Scenario: Tentativa de clonar ciclo com título vazio
- **WHEN** o usuário aciona a clonagem de ciclo com título vazio ou apenas espaços
- **THEN** o sistema exibe aviso de validação e não cria ciclo nem copia registros filhos

#### Scenario: Falha parcial ao clonar registros filhos de um ciclo
- **WHEN** ocorre erro de persistência durante a cópia de critérios ou casos de teste após criar o novo ciclo
- **THEN** o sistema registra o erro, informa claramente o usuário e executa compensação/rollback ou orientação explícita sem falhar silenciosamente
