# Proposal

## Why

O ambiente implantado no Streamlit Cloud apresenta `TypeError: render_dashboard_tab() got an unexpected keyword argument 'df_crits'` e a aba Dashboard quebra. O código local e o `origin/main` (commit `7d5719f`) já contêm a assinatura atualizada com `df_crits`, `links`, `evidences`, `cycle_meta` e `cycles_df`; o traceback indica, portanto, uma implantação inconsistente (chamador novo + módulo `app/ui/tabs/dashboard.py` antigo em cache). Mesmo com a correção de implantação, o chamador precisa tolerar essa defasagem sem derrubar a aplicação e sem esconder a causa.

## What Changes

- Tornar a invocação de `render_dashboard_tab` em `QaGovernance.py` compatível com a assinatura realmente disponível no runtime: detectar se o renderizador aceita os parâmetros de contexto e enviá-los somente quando suportados.
- Quando o renderizador estiver desatualizado, renderizar a visão básica (gráficos de execução e defeitos) com os três argumentos posicionais e exibir aviso claro em português orientando Reiniciar/Reimplantar o app, sem lançar `TypeError`.
- Manter o comportamento integral (painel executivo, cobertura e visão de projetos) quando o renderizador atual estiver disponível, sem avisos espúrios.
- Adicionar testes de regressão para assinatura atual e assinatura legada.
- Nenhuma mudança de contrato público, esquema de dados ou dependências.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `qa-dashboard`: adiciona requisito de invocação resiliente da aba Dashboard, com degradação controlada e aviso diagnóstico quando o renderizador não aceita o contexto completo.

## Impact

- `QaGovernance.py`: chamada na aba `Dashboard` (`tabs[0]`) passa a usar uma verificação de compatibilidade.
- `tests/test_pdf_and_ui.py` (ou teste equivalente): novos casos cobrindo renderizador atual e legado.
- Implantação: continua necessário reiniciar/reimplantar o Streamlit Cloud para eliminar o módulo em cache; a mudança de código apenas evita a quebra e torna a causa visível.
