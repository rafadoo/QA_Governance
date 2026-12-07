# Spec Delta — `test-execution` (`refinamento-ui-rastreabilidade-evidencias`)

## MODIFIED Requirements

### Requirement: Filtro de casos sem critério vinculado e associação múltipla na Execução Rápida
O sistema MUST oferecer filtro rápido na aba Execução para exibir apenas casos de teste sem critério de aceite vinculado e permitir associar ou remover múltiplos critérios de aceite diretamente no painel de Execução Rápida para o caso selecionado, mantendo os seletores, status e observação sincronizados com alterações feitas em outras abas, na grade tabular (`Salvar Execução`) ou via importação/clonagem.

#### Scenario: Filtragem de casos de teste sem critério vinculado
- **WHEN** o usuário ativa a opção `"Somente sem critério vinculado"` nos filtros da aba Execução
- **THEN** a listagem e o seletor da Execução Rápida exibem apenas os casos de teste do ciclo sem vínculo em `criterio_caso_vinculos`

#### Scenario: Associação múltipla de critérios na Execução Rápida
- **WHEN** o usuário seleciona um caso `CT-XXX` na Execução Rápida, marca múltiplos critérios do ciclo (`CA-001`, `CA-003`) e confirma a gravação dos vínculos
- **THEN** o sistema sincroniza as associações em `criterio_caso_vinculos` para `(exec_id, crit_id, test_id)`, preserva vínculos dos demais casos, exibe confirmação visual e invalida o cache de PDF do ciclo

#### Scenario: Sincronização da Execução Rápida após vínculo alterado na aba Critérios ou edição em grade
- **WHEN** o usuário altera vínculos na aba Critérios ou salva alterações de status/observação na grade (`"Salvar Execução"`) ou via importação
- **THEN** a Execução Rápida recarrega exibindo imediatamente os critérios vinculados, o status e a observação atualizados para o caso selecionado

### Requirement: Listagem de evidências e abertura contextual na aba Evidências
O sistema MUST listar na Execução Rápida as evidências já vinculadas ao caso de teste em foco (atualizando a lista imediatamente após novo upload) e disponibilizar ação para abrir e consultar essas evidências na aba dedicada de Evidências preservando o contexto do ciclo ativo (`exec_id`) e do caso (`test_id`) em sessão.

#### Scenario: Exibição das evidências vinculadas ao caso em foco na Execução Rápida
- **WHEN** o usuário seleciona um caso `CT-XXX` na Execução Rápida que já possui anexos registrados em `evidencias`
- **THEN** o painel exibe a contagem e a lista das evidências vinculadas ao caso selecionado (e orientação clara caso ainda não existam anexos)

#### Scenario: Atualização imediata após anexar evidência na Execução Rápida
- **WHEN** o usuário envia uma imagem válida pelo uploader da Execução Rápida para o caso em foco
- **THEN** o sistema salva a evidência, invalida o cache de PDF e recarrega a interface exibindo imediatamente o novo anexo na contagem e lista do caso

#### Scenario: Navegação da Execução Rápida para a aba dedicada de Evidências
- **WHEN** o usuário aciona a ação para consultar evidências do caso em foco na Execução Rápida
- **THEN** o sistema grava `exec_id` e `test_id` no contexto de sessão, alterna a navegação para a aba dedicada `"Evidências"` e exibe os anexos filtrados para aquele caso
