# Tasks

## 1. Compatibilidade de assinatura na chamada do Dashboard

- [x] 1.1 Adicionar em `QaGovernance.py` um auxiliar que inspecione a assinatura de `render_dashboard_tab` e determine se `df_crits`, `links`, `evidences`, `cycle_meta` e `cycles_df` são aceitos (incluindo `**kwargs`); verificar com um teste que o renderizador atual é classificado como compatível e um stub de três argumentos como legado.
- [x] 1.2 Alterar a chamada em `tabs[0]` para usar o auxiliar: com renderizador compatível, enviar todos os parâmetros de contexto como hoje; verificar que os testes existentes de Dashboard com contexto completo continuam passando sem aviso de compatibilidade.
- [x] 1.3 Implementar o caminho de fallback com os três argumentos posicionais e `st.warning` em português orientando reiniciar/reimplantar o app; verificar com teste que um renderizador legado não gera exceção, exibe o aviso e mantém gráficos e abas seguintes navegáveis.

## 2. Regressão e validação

- [x] 2.1 Adicionar testes automatizados cobrindo os cenários da spec `qa-dashboard` (renderizador atual, renderizador legado e continuidade das demais abas); verificar com `./venv/bin/python -m pytest -q tests/test_pdf_and_ui.py -k dashboard`.
- [x] 2.2 Executar a suíte completa com `./venv/bin/python -m pytest -q` e o validador `openspec validate --change "corrige-dashboard-df-crits"`; verificar que não há regressões e que os artefatos da change são válidos.
- [x] 2.3 Revisar `git diff` confirmando que as alterações ficam restritas a `QaGovernance.py` e testes, sem mudanças em dependências; verificar que o comportamento em produção exigirá apenas reinício/redeploy do Streamlit Cloud.

## Workflow follow-up

- Após revisão, arquivar a change com `openspec archive corrige-dashboard-df-crits` e sincronizar a spec `qa-dashboard` quando solicitado.
