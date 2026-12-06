# Spec Delta — `test-execution` (`ux-produtividade-qa`)

## ADDED Requirements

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
O sistema MUST fornecer filtros práticos na aba Execução (módulo, status e busca textual), execução rápida por caso selecionado com atualização direta de `Status` e `Observacao`, atalho para pré-preencher/registrar bug em falhas e upload direto de evidências vinculado ao caso em execução.

#### Scenario: Filtragem e atualização rápida de status e observação
- **WHEN** o usuário filtra os casos por módulo, status ou texto, seleciona um `CT-XXX` no painel de execução rápida, altera o `Status` e registra uma `Observacao`
- **THEN** o registro correspondente é atualizado de forma segura no Supabase sem apagar os demais casos filtrados da grade

#### Scenario: Atalho para reportar bug a partir de caso com falha
- **WHEN** o usuário marca um caso de teste como `"Falha"` ou `"Bloqueado"` e aciona o atalho de registro de falha
- **THEN** o sistema permite criar o bug vinculado ao módulo e contexto do caso de teste com feedback claro de sucesso

#### Scenario: Upload de evidência diretamente na aba Execução
- **WHEN** o usuário anexa uma imagem válida para o caso selecionado diretamente na aba Execução
- **THEN** o sistema valida a imagem antes do envio, salva no Supabase Storage e registra o vínculo na tabela `evidencias` sem exigir navegação manual para a aba Exportar
