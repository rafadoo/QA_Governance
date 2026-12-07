# Design

## Context

O repositório local e `origin/main` estão no commit `7d5719f`, que já inclui `df_crits`, `links`, `evidences`, `cycle_meta` e `cycles_df` na assinatura de `render_dashboard_tab` e a chamada correspondente em `QaGovernance.py` (`tabs[0]`). Os testes locais de Dashboard passam. O traceback de produção, porém, mostra a chamada nova com a assinatura antiga de três parâmetros — ou seja, o módulo `app/ui/tabs/dashboard.py` implantado está defasado em relação ao chamador. A correção não é "adicionar o parâmetro faltante" no código-fonte (ele já existe), mas tornar o chamador resistente a essa defasagem e comunicá-la ao usuário. Ver proposal.md - Why.

## Goals / Non-Goals

**Goals:**
- Eliminar o `TypeError` na aba Dashboard mesmo quando o módulo implantado estiver desatualizado.
- Preservar integralmente o painel executivo quando as versões estiverem alinhadas.
- Tornar explícita a causa da degradação (implantação inconsistente) e a ação operacional necessária.
- Cobrir ambos os caminhos com testes automatizados no venv do projeto.

**Non-Goals:**
- Reescrever ou reduzir os recursos do `render_dashboard_tab` atual.
- Alterar outras abas, repositórios, modelos de dados ou dependências.
- Modificar a configuração do Streamlit Cloud (reinício/redeploy continua sendo passo operacional manual).
- Silenciar erros reais de renderização que não sejam de assinatura.

## Decisions

- **Detecção por introspecção da assinatura, não `try/except TypeError`.** `inspect.signature` permite identificar precisamente quais parâmetros o renderizador aceita. Um `try/except` amplo poderia engolir `TypeError` originados dentro da renderização e esconder defeitos legítimos.
- **Compatibilidade por presença dos parâmetros nomeados.** O chamador verifica `df_crits`, `links`, `evidences`, `cycle_meta` e `cycles_df`; também trata a presença de parâmetro `**kwargs` como suporte implícito. Se todos estiverem disponíveis, mantém a chamada atual; caso contrário, usa apenas os três argumentos posicionais.
- **Aviso diagnóstico no caminho de fallback.** O aviso usa texto em português e orienta reiniciar/reimplantar o app, para que a defasagem não seja confundida com ausência de dados ou falha do Supabase.
- **Implementação localizada no chamador.** Alterar apenas `app/ui/tabs/dashboard.py` não resolveria o problema em uma implantação que ainda sirve a versão antiga desse arquivo; a defesa precisa estar em `QaGovernance.py`, que já é carregado na versão nova.

### Alternativas consideradas

- *Adicionar `**kwargs` à função do dashboard*: não afetaria o módulo antigo implantado e pode ocultar incompatibilidades reais.
- *Fazer deploy/reboot sem mudança de código*: resolve o sintoma, mas deixa a aplicação frágil a futuras defasagens parciais e não explica ao usuário o que aconteceu.
- *Fixar versão de dependências*: sem relação com a causa observada.

## Risks / Trade-offs

- [O renderizador legado não mostra painel executivo, cobertura nem visão de ciclos] → Mitigado pelo aviso explícito e pelo reinício/redeploy operacional; a degradação é preferível à quebra total da página.
- [Introspecção pode classificar incorretamente funções com `**kwargs`] → Mitigado por tratar `VAR_KEYWORD` como suporte e manter a chamada completa; testes cobrem assinatura nominal e legada.
- [Custo de `inspect.signature` a cada rerun do Streamlit] → Desprezível (função de módulo, sem I/O); pode ser memoizado se necessário, sem alterar comportamento.
- [Aviso repetido em cada interação] → Aceitável porque sinaliza estado de implantação inconsistente que exige ação; o texto é conciso.

## Migration Plan

1. Aplicar as mudanças em `QaGovernance.py` e testes; validar com `./venv/bin/python -m pytest -q`.
2. Fazer commit/push e aguardar o deploy do Streamlit Cloud.
3. Reiniciar o app na nuvem (Clear cache / Reboot) para garantir que o módulo `app/ui/tabs/dashboard.py` atualizado seja carregado.
4. Verificar em produção: aba Dashboard sem `TypeError` e sem aviso de compatibilidade. Rollback: reverter apenas o trecho da chamada em `QaGovernance.py`.

## Open Questions

Nenhuma. A origem da falha foi confirmada por comparação entre o commit local/remoto e a assinatura antiga visível no histórico (`e7016cb`).
