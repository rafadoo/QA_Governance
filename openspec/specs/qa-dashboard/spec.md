# Dashboard de Indicadores de QA

## Purpose

Apresenta visualizações gráficas em Plotly para acompanhamento do progresso dos casos de teste por status e funcionalidade, bem como indicadores de prioridade e integração dos defeitos do ciclo ativo.

## Requirements

### Requirement: Gráficos de progresso da execução de testes
Na aba `"Dashboard"`, quando `df_t` não estiver vazio, o sistema MUST renderizar em duas colunas os gráficos `"Status Geral"` e `"Módulos"` com `CORES_GRAF` cobrindo todos os valores de `STATUS_OPCOES` (incluindo `"N/A"`), e MUST exibir mensagem informativa de estado vazio quando `df_t` não possuir casos de teste cadastrados no ciclo ativo.

#### Scenario: Exibição do dashboard com casos de teste cadastrados
- **WHEN** o ciclo ativo possui ao menos um caso de teste e o usuário acessa a aba `"Dashboard"`
- **THEN** os gráficos `"Status Geral"` e `"Módulos"` são exibidos lado a lado

#### Scenario: Dashboard em ciclo sem casos de teste
- **WHEN** `df_t` está vazio e o usuário visualiza a aba `"Dashboard"`
- **THEN** o sistema exibe mensagem informativa orientando o cadastro de casos de teste na aba `"Execução"`

### Requirement: Gráficos de indicadores de defeitos
Quando `df_bugs` não estiver vazio, o sistema MUST renderizar a seção `"Indicadores de Defeitos"` (`"Bugs por Prioridade"` e `"Status de Correção vs Integração"`) estritamente dentro do contexto da aba `"Dashboard"` (`with tabs[0]:`), não a exibindo abaixo das demais abas.

#### Scenario: Exibição de indicadores quando há defeitos no ciclo
- **WHEN** existem registros em `bugs` para o `exec_id` ativo e o usuário visualiza a aba `"Dashboard"`
- **THEN** os gráficos `"Bugs por Prioridade"` e `"Status de Correção vs Integração"` são exibidos dentro da aba `"Dashboard"`

#### Scenario: Navegação para outras abas com bugs cadastrados
- **WHEN** o ciclo possui bugs cadastrados e o usuário seleciona as abas `"Critérios"`, `"Execução"`, `"Exportar"` ou `"Bugs"`
- **THEN** os gráficos `"Bugs por Prioridade"` e `"Status de Correção vs Integração"` não são duplicados ou vazados abaixo dessas abas
