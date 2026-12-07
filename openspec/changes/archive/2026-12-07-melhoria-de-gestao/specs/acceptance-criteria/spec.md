## ADDED Requirements

### Requirement: Filtros operacionais e visualização clara de critérios longos
Na aba `"Critérios"`, o sistema MUST oferecer filtros práticos por módulo, status, prioridade e busca textual (além do filtro de critérios sem vínculo), exibindo a contagem filtrada e apresentando o título completo do ciclo e colunas de descrição com leitura confortável para textos longos.

#### Scenario: Filtragem combinada de critérios na aba Critérios
- **WHEN** o usuário aplica filtro por módulo, status, prioridade ou texto na aba `"Critérios"`
- **THEN** a visualização de cobertura e resumo exibe os critérios correspondentes com contagem atualizada e preserva os critérios ocultos ao salvar alterações

#### Scenario: Leitura de descrição longa de critério
- **WHEN** um critério possui descrição extensa na aba `"Critérios"`
- **THEN** a grade e a visão de cobertura exibem configuração adequada de largura/consulta permitindo ler o conteúdo completo sem perda silenciosa
