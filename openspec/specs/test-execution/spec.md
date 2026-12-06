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
