# Execução de Casos de Teste

## Purpose

Permite planejar, editar e atualizar o status de execução dos casos de teste de um ciclo ativo, mantendo o vínculo de módulo/funcionalidade usado pelo dashboard, evidências e report de bugs.

## Requirements

### Requirement: Carregamento de casos de teste do ciclo ativo
O sistema MUST consultar `test_id`, `funcionalidade`, `titulo`, `passos`, `esperado`, `status` e `observacao` da tabela `casos_teste` para o `exec_id` selecionado com ordenação determinística, mapeando-os para as sete colunas padronizadas e tratando exceções da API Supabase.

#### Scenario: Ciclo com casos de teste existentes
- **WHEN** a tabela `casos_teste` retorna registros para o `exec_id` ativo
- **THEN** o DataFrame `df_t` é preenchido com as sete colunas padronizadas em ordem determinística

#### Scenario: Ciclo sem casos de teste
- **WHEN** a tabela `casos_teste` retorna vazio para o `exec_id` ativo
- **THEN** o sistema cria um DataFrame `df_t` vazio preservando a estrutura das sete colunas

#### Scenario: Ordenação consistente após edições
- **WHEN** casos de teste são editados e a página é recarregada
- **THEN** a listagem mantém ordem determinística por identificador

### Requirement: Criação de novo caso de teste com ID automático
O sistema MUST gerar o próximo `CT-XXX` a partir do maior sufixo numérico válido entre os casos de teste do ciclo, sem uso de `except:` nu, inserindo com `status` `"Pendente"` e tratando erros de inserção no Supabase.

#### Scenario: Criação incremental de caso de teste
- **WHEN** o usuário clica em `"➕ Novo Caso de Teste"` em um ciclo cujo maior identificador é `"CT-010"`
- **THEN** um registro com `test_id` `"CT-011"` e `status` `"Pendente"` é inserido em `casos_teste` e a página é recarregada

#### Scenario: Falha ao inserir novo caso de teste
- **WHEN** o Supabase retorna erro ao inserir o novo `CT-XXX`
- **THEN** o sistema exibe mensagem de erro sem interromper a sessão do usuário

### Requirement: Edição tabular e sincronização de execução de testes
Ao acionar `"Salvar Execução"`, o sistema MUST sanitizar valores `NaN`/`None`, validar `ID` não vazio/não duplicado e sincronizar os casos de teste sem exclusão prévia destrutiva, alertando ou preservando consistência caso existam evidências vinculadas a um `test_id` removido ou renomeado.

#### Scenario: Persistência dos resultados de execução
- **WHEN** o usuário atualiza status, passos, resultado esperado ou observações válidas e clica em `"Salvar Execução"`
- **THEN** os registros são sincronizados de forma segura no Supabase e a mensagem `"Sincronizado!"` é exibida

#### Scenario: Salvamento seguro com valores ausentes em células opcionais
- **WHEN** campos como `Passos`, `Esperado` ou `Observacao` estão `NaN` ou `None` no DataFrame editado
- **THEN** os valores são convertidos em strings vazias antes do envio ao Supabase e o status padrão `"Pendente"` é garantido

#### Scenario: Falha de persistência durante salvamento de execução
- **WHEN** o Supabase falha ao persistir alterações em `casos_teste`
- **THEN** os casos de teste anteriores permanecem intactos no banco e o usuário recebe mensagem de falha

### Requirement: Criação rápida de casos de teste com templates e autopreenchimento
O sistema MUST disponibilizar criação rápida de casos de teste com templates (passos e resultado esperado iniciais) e autopreenchimento de `Funcionalidade` recorrente no ciclo, gerando `CT-XXX` automático e exibindo confirmação visual imediata.

#### Scenario: Criação de caso de teste a partir de template
- **WHEN** o usuário escolhe um template no formulário rápido de casos de teste e confirma a criação
- **THEN** o sistema preenche passos e resultado esperado do template, sugere a última funcionalidade usada no ciclo, cria o `CT-XXX` com `Status` `"Pendente"` e exibe mensagem confirmando o ID gerado

### Requirement: Clonagem de casos de teste no ciclo e entre ciclos
O sistema MUST permitir clonar casos de teste selecionados dentro do mesmo ciclo (gerando novos `CT-XXX` sequenciais) ou para outro ciclo acessível pelo usuário, com opção explícita para resetar `Status` para `"Pendente"` e limpar `Observacao` ou preservar os valores atuais.

#### Scenario: Duplicação de caso de teste no mesmo ciclo com reset de execução
- **WHEN** o usuário seleciona um ou mais casos de teste no ciclo ativo e aciona a duplicação escolhendo resetar status e observações
- **THEN** novos registros são criados no mesmo ciclo com novos `CT-XXX`, copiando `Funcionalidade`, `Titulo`, `Passos` e `Esperado`, com `Status` `"Pendente"` e `Observacao` vazia

#### Scenario: Cópia de casos de teste para outro ciclo
- **WHEN** o usuário seleciona casos de teste e escolhe cloná-los para um ciclo destino acessível
- **THEN** o sistema gera novos `CT-XXX` compatíveis com os IDs já existentes no ciclo destino e persiste os casos sem afetar o ciclo de origem

### Requirement: Importação em lote de casos de teste
O sistema MUST permitir importar casos de teste em lote via arquivos CSV, JSON ou planilha `.xlsx`, com pré-visualização, validação prévia de campos obrigatórios, relatório de erros por linha e estratégia configurável para IDs duplicados (`Ignorar`, `Atualizar` ou `Gerar novos IDs`).

#### Scenario: Importação em lote de casos de teste com pré-visualização
- **WHEN** o usuário carrega um arquivo válido de casos de teste e confirma a importação
- **THEN** todos os registros válidos são normalizados (com `Status` padrão `"Pendente"` quando omitido) e persistidos no ciclo ativo exibindo contagem de itens processados

#### Scenario: Importação rejeitada por erro de formato ou validação
- **WHEN** o arquivo contém JSON/CSV malformado, `.xlsx` inválido ou linhas sem título obrigatório
- **THEN** o sistema informa os erros encontrados na pré-visualização e não altera os casos de teste persistidos no ciclo

### Requirement: Fluxo ágil de execução, observações, registro de falha e evidência direta
O sistema MUST fornecer filtros práticos na aba Execução (módulo, status, busca textual e sem vínculo), execução rápida com visualização clara e com quebra automática de linha para títulos, módulos, passos e resultados esperados longos, atualização direta de `Status` e `Observacao`, atalho para registrar bug em falhas e upload direto de evidências vinculado ao caso.

#### Scenario: Exibição legível de caso de teste com título e passos longos na Execução Rápida
- **WHEN** o usuário seleciona na Execução Rápida um caso de teste com título extenso, módulo longo, múltiplos passos ou resultado esperado longo
- **THEN** os detalhes do caso são exibidos com quebra automática de linha legível (sem rolagem horizontal forçada) e o contexto completo permanece visível acima dos campos de execução

#### Scenario: Filtragem e atualização rápida de status e observação
- **WHEN** o usuário filtra os casos por módulo, status ou texto, seleciona um `CT-XXX` no painel de execução rápida, altera o `Status` e registra uma `Observacao`
- **THEN** o registro correspondente é atualizado de forma segura no Supabase sem apagar os demais casos filtrados da grade

#### Scenario: Atalho para reportar bug a partir de caso com falha
- **WHEN** o usuário marca um caso de teste como `"Falha"` ou `"Bloqueado"` e aciona o atalho de registro de falha
- **THEN** o sistema permite criar o bug vinculado ao módulo e contexto do caso de teste com feedback claro de sucesso

#### Scenario: Upload de evidência diretamente na aba Execução
- **WHEN** o usuário anexa uma imagem válida para o caso selecionado diretamente na aba Execução
- **THEN** o sistema valida a imagem antes do envio, salva no Supabase Storage e registra o vínculo na tabela `evidencias` sem exigir navegação manual para a aba Exportar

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
