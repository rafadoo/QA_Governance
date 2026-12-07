# Spec Delta

## ADDED Requirements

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
