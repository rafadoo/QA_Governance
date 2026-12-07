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

### Requirement: Filtros operacionais e visualização clara de critérios longos
Na aba `"Critérios"`, o sistema MUST oferecer filtros práticos por módulo, status, prioridade e busca textual (além do filtro de critérios sem vínculo), exibindo a contagem filtrada e apresentando o título completo do ciclo e colunas de descrição com leitura confortável para textos longos.

#### Scenario: Filtragem combinada de critérios na aba Critérios
- **WHEN** o usuário aplica filtro por módulo, status, prioridade ou texto na aba `"Critérios"`
- **THEN** a visualização de cobertura e resumo exibe os critérios correspondentes com contagem atualizada e preserva os critérios ocultos ao salvar alterações

#### Scenario: Leitura de descrição longa de critério
- **WHEN** um critério possui descrição extensa na aba `"Critérios"`
- **THEN** a grade e a visão de cobertura exibem configuração adequada de largura/consulta permitindo ler o conteúdo completo sem perda silenciosa
