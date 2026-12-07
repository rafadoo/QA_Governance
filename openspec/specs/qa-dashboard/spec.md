# Dashboard de Indicadores de QA

## Purpose

Apresenta visualizações gráficas em Plotly para acompanhamento do progresso dos casos de teste por status e funcionalidade, bem como indicadores de prioridade e integração dos defeitos do ciclo ativo.

## Requirements

### Requirement: Gráficos de progresso da execução de testes
Na aba `"Dashboard"`, quando houver casos de teste cadastrados, o sistema MUST renderizar os gráficos `"Status Geral"` e `"Módulos"` com dados previamente agregados por categoria, normalizando módulos e status ausentes, cobrindo todos os valores de status válidos e garantindo legibilidade de rótulos longos por meio de quebra de texto, abreviação controlada no eixo e texto integral no tooltip.

#### Scenario: Exibição do dashboard com casos de teste cadastrados
- **WHEN** o ciclo ativo possui ao menos um caso de teste e o usuário acessa a aba `"Dashboard"`
- **THEN** os gráficos `"Status Geral"` e `"Módulos"` são exibidos lado a lado

#### Scenario: Exibição de gráficos com nomes de módulos longos ou múltiplos módulos
- **WHEN** o ciclo ativo possui casos de teste distribuídos em módulos com nomes longos ou acima de cinco módulos distintos
- **THEN** o gráfico `"Módulos"` exibe contagens agregadas em formato legível sem sobreposição de rótulos nos eixos e preserva o nome completo do módulo no tooltip

#### Scenario: Normalização de módulos ou status em branco nos gráficos
- **WHEN** existem casos de teste com `Funcionalidade` ou `Status` vazio ou `NaN`
- **THEN** o sistema agrupa esses registros sob rótulo explícito (`"Sem Módulo"` / `"Pendente"`) sem gerar fatias ou barras sem identificação

#### Scenario: Dashboard em ciclo sem casos de teste
- **WHEN** não há casos de teste cadastrados no ciclo ativo e o usuário visualiza a aba `"Dashboard"`
- **THEN** o sistema exibe mensagem informativa orientando o cadastro de casos de teste na aba `"Execução"` sem omitir os demais indicadores disponíveis do ciclo

### Requirement: Gráficos de indicadores de defeitos
Quando houver defeitos cadastrados no ciclo, o sistema MUST renderizar a seção `"Indicadores de Defeitos"` (`"Bugs por Prioridade"` e `"Status de Correção vs Integração"`) estritamente dentro da aba `"Dashboard"` com dados agregados, paleta semântica consistente, normalização de rótulos ausentes e legibilidade garantida para títulos ou categorias extensas.

#### Scenario: Exibição de indicadores quando há defeitos no ciclo
- **WHEN** existem registros em `bugs` para o `exec_id` ativo e o usuário visualiza a aba `"Dashboard"`
- **THEN** os gráficos agregados `"Bugs por Prioridade"` e `"Status de Correção vs Integração"` são exibidos dentro da aba `"Dashboard"` sem rótulos cortados ou sobrepostos

#### Scenario: Navegação para outras abas com bugs cadastrados
- **WHEN** o ciclo possui bugs cadastrados e o usuário seleciona outras abas da aplicação
- **THEN** os gráficos de indicadores de defeitos permanecem contidos apenas na aba `"Dashboard"`

### Requirement: Painel executivo com visão clara do estado atual do ciclo
Na aba `"Dashboard"`, o sistema MUST exibir um painel executivo no topo apresentando o título completo do projeto/ciclo sem cortes, status do ciclo, data, indicador consolidado de prontidão de QA e cartões numéricos com total de casos, taxa de execução, taxa de aprovação (`OK`), falhas/bloqueios, cobertura de critérios de aceite e bugs abertos/críticos.

#### Scenario: Ciclo em andamento com falhas e bugs abertos
- **WHEN** o ciclo possui casos com status `"Falha"` ou `"Bloqueado"` ou defeitos abertos de prioridade `"Alta"`/`"Critica"`
- **THEN** o painel executivo exibe o status de prontidão `"Com Bloqueios / Atenção"` acompanhado dos percentuais de execução, aprovação, cobertura de critérios e contagem de bugs abertos

#### Scenario: Ciclo com todos os casos aprovados e sem bloqueios
- **WHEN** todos os casos de teste aplicáveis estão `"OK"` (ou `"N/A"`), sem falhas/bloqueios e sem bugs abertos críticos
- **THEN** o painel executivo exibe indicador positivo `"Apto para Liberação"` e as métricas consolidadas do estado atual

### Requirement: Detalhamento tabular por módulo, pendências e visão de projetos
A aba `"Dashboard"` MUST apresentar uma tabela consolidada de saúde por módulo (totais, executados, aprovados, falhas/bloqueios, taxa de aprovação e bugs vinculados), destaque objetivo dos itens críticos pendentes ou reprovados e uma visão resumida dos projetos/ciclos acessíveis ao usuário para acompanhamento gerencial.

#### Scenario: Consulta do estado atual por módulo com nomes extensos
- **WHEN** o usuário visualiza a seção de saúde por módulo na aba `"Dashboard"`
- **THEN** a tabela exibe os indicadores consolidados de cada módulo com largura e quebra adequadas, permitindo identificar rapidamente onde estão as falhas e pendências

#### Scenario: Visão geral de múltiplos ciclos na gestão de projetos
- **WHEN** o usuário possui múltiplos ciclos/projetos cadastrados e acessa a visão resumida de ciclos no Dashboard
- **THEN** o sistema lista os ciclos acessíveis com projeto, título completo, data e status do ciclo sem exigir troca manual de ciclo para consulta básica

### Requirement: Invocação resiliente da aba Dashboard
Ao abrir a aba `"Dashboard"`, o sistema MUST verificar se o renderizador disponível aceita os parâmetros opcionais de contexto (critérios, vínculos, evidências, metadados do ciclo e lista de ciclos) e enviá-los somente quando forem suportados, garantindo que uma defasagem entre o chamador e o módulo implantado não encerre a aplicação com `TypeError`.

#### Scenario: Renderizador com suporte ao contexto completo
- **WHEN** o renderizador da aba `"Dashboard"` aceita os parâmetros opcionais de contexto e o usuário abre o ciclo ativo
- **THEN** o sistema envia critérios, vínculos, evidências, metadados e ciclos, exibe o painel executivo com cobertura e indicadores completos e não apresenta aviso de compatibilidade

#### Scenario: Renderizador legado sem suporte ao contexto
- **WHEN** o renderizador implantado aceita apenas os três argumentos posicionais (ciclo, casos de teste e defeitos) e o usuário abre o ciclo ativo
- **THEN** o sistema chama o renderizador apenas com os três argumentos posicionais, exibe os gráficos de execução e defeitos disponíveis e apresenta aviso em português explicando que o módulo do Dashboard está desatualizado e que o app precisa ser reiniciado/reimplantado

#### Scenario: Continuidade das demais abas após degradação
- **WHEN** o aviso de renderizador desatualizado for exibido na aba `"Dashboard"`
- **THEN** nenhuma exceção é propagada e as abas seguintes permanecem navegáveis e renderizáveis normalmente
