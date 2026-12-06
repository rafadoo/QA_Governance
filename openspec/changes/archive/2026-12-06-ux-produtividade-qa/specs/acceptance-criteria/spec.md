# Spec Delta — `acceptance-criteria` (`ux-produtividade-qa`)

## ADDED Requirements

### Requirement: Criação rápida de critérios com templates e autopreenchimento
O sistema MUST oferecer criação rápida de critérios de aceite com seleção de template pré-definido e autopreenchimento contextual de `Funcionalidade`, `Tipo`, `Prioridade` e `Responsavel` a partir dos últimos valores utilizados no ciclo, exibindo confirmação visual com o `CA-XXX` gerado.

#### Scenario: Criação rápida usando template e valores recorrentes
- **WHEN** o usuário seleciona um template (ou criação padrão) no painel de criação rápida, ajusta os campos pré-preenchidos e aciona a criação
- **THEN** o sistema gera o próximo `CA-XXX` sequencial, persiste o critério no ciclo com `Status` `"Pendente"` e exibe feedback visual claro identificando o ID criado

#### Scenario: Falha de validação ao criar critério rápido
- **WHEN** o usuário tenta criar um critério rápido sem preencher descrição mínima obrigatória
- **THEN** o sistema exibe aviso de validação claro sem inserir registro vazio no Supabase

### Requirement: Importação em lote de critérios de aceite
O sistema MUST permitir importar critérios de aceite a partir de arquivos CSV, JSON ou planilha `.xlsx`, exibindo pré-visualização tabular, relatório de erros de validação antes da gravação e opção explícita para tratar IDs duplicados (`Ignorar duplicados`, `Atualizar existentes` ou `Gerar novos IDs`).

#### Scenario: Pré-visualização e importação em lote válida
- **WHEN** o usuário envia um arquivo CSV, JSON ou `.xlsx` válido e confirma a importação após revisar a pré-visualização
- **THEN** os critérios válidos são normalizados, recebem `CA-XXX` automático quando sem ID, são persistidos de forma não destrutiva e o sistema exibe resumo quantitativo de inseridos, atualizados e ignorados

#### Scenario: Arquivo com colunas ausentes ou linhas inválidas
- **WHEN** o arquivo enviado possui formato não suportado, campos obrigatórios ausentes ou linhas com erro de esquema
- **THEN** o sistema bloqueia a gravação ou destaca exatamente as linhas inválidas na pré-visualização sem corromper critérios já existentes no ciclo

#### Scenario: Resolução explícita de IDs duplicados na importação
- **WHEN** o lote importado contém `CA-XXX` já existente no ciclo ativo
- **THEN** o sistema aplica exatamente a política selecionada pelo usuário (`Ignorar`, `Atualizar` ou `Gerar novo ID`) antes de sincronizar no Supabase
