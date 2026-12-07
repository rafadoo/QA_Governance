# Design: Refinamento de Estado e Sincronização na UI (`refinamento-ui-rastreabilidade-evidencias`)

## Context

A arquitetura modular atual carrega os dados do ciclo ativo (`df_c`, `df_t`, `df_bugs`, `evidences`, `links`) no topo de [QaGovernance.py](../../../QaGovernance.py) antes de renderizar as abas em `st.tabs(..., key="main_tabs", on_change="rerun")`. Veja [proposal.md](proposal.md) para os problemas observados em sessão durante a revisão do front-end.

## Goals / Non-Goals

**Goals:**
- Garantir que widgets stateful com `key` explícita (`st.multiselect` de vínculos, `quick_status`, `quick_obs`) reflitam alterações persistidas vindas de outra aba, grade tabular ou importação/clonagem sem perder edições locais em andamento quando o dado do servidor não mudou.
- Tornar imediata a atualização visual após `"Salvar Critérios"`, `"Salvar Execução"` e upload em `render_evidence_uploader`.
- Garantir invalidação de `st.session_state["pdf_final"]` em 100% das mutações que alteram o conteúdo do relatório PDF do ciclo ativo.
- Preservar compatibilidade total com Python 3.13, Streamlit 1.68+, `plotly<6`, `kaleido==0.2.1`, `fpdf2`, `openpyxl` e `Pillow`.

**Non-Goals:**
- Alterar tabelas/migrações SQL ou assinaturas dos repositórios em `app/repositories/`.
- Alterar o contrato de navegação contextual `evidence_view_context` + `main_tabs` já validado para a aba `"Evidências"`.

## Decisions

### 1. Sincronização de `st.session_state` guiada por assinatura de dados do servidor
- **Problema técnico:** No Streamlit, quando um widget possui `key="k"`, o parâmetro `default`/`value`/`index` é aplicado apenas na primeira criação de `st.session_state["k"]`. Em reruns subsequentes, valores alterados externamente (ex.: vínculo salvo em outra aba ou status alterado via grade) são ignorados.
- **Decisão:** Criar um helper pequeno e reutilizável em `app/ui/` (ou em `app/ui/components/state_sync.py` / `evidence_uploader.py`) para sincronizar a chave do widget apenas quando a assinatura do valor vindo do banco mudar em relação ao último valor sincronizado:
  - Manter uma chave auxiliar `f"{widget_key}__synced_sig"` (ex.: `tuple(sorted(server_values))` ou `(status, obs)`).
  - Se `widget_key not in st.session_state` **ou** `st.session_state.get(sig_key) != server_signature`: gravar `st.session_state[widget_key] = server_value` e `st.session_state[sig_key] = server_signature`.
  - Quando o usuário interage localmente no widget sem mudar o servidor (`sig_key == server_signature`), a edição local do usuário é preservada intacta até ele clicar em "Salvar"!
- **Alternativas consideradas:**
  - *Incluir hash dos vínculos dentro da `key` do widget:* Rejeitada porque recriar a `key` fecha/reseta foco ou descarta seleções se o usuário ainda estiver interagindo, além de acumular chaves antigas em `st.session_state`.
  - *Remover `key` dos widgets:* Rejeitada porque impede controle previsível em `AppTest` e callbacks.

### 2. Flash message + `st.rerun()` após mutações em grade e upload de evidências
- **Decisão:**
  - Em [`render_evidence_uploader`](../../../app/ui/components/evidence_uploader.py), aceitar parâmetro opcional `flash_key: str | None = None`: quando informado (ou usando chave padrão por prefixo/ciclo exibida pelo próprio componente), gravar a confirmação `"Evidência salva no Storage!"` em sessão e chamar `st.rerun()`, garantindo que a lista de evidências da Execução Rápida e a aba `"Evidências"` recarreguem imediatamente os registros vindos de `fetch_evidences`.
  - Em `"Salvar Critérios"` ([criteria.py](../../../app/ui/tabs/criteria.py)) e `"Salvar Execução"` ([execution.py](../../../app/ui/tabs/execution.py)), gravar mensagens de sucesso/aviso (`orphaned_test_ids`) em `flash_key` (suportando aviso + sucesso) e chamar `st.rerun()`, para que o resumo de cobertura, Execução Rápida, Dashboard e aba Evidências reflitam imediatamente as edições.

### 3. Invalidação completa de `pdf_final` e visibilidade de cobertura/download
- **Decisão:**
  - Chamar `invalidate_cycle_pdf_cache(exec_id)` também em `create_empty_criterion`, `create_criterion`, `create_empty_test`, `create_test` e `clone_tests(..., dest_exec_id=dest_cycle[0])` (para `dest_cycle[0]` quando igual a `exec_id`).
  - Exibir na aba **Critérios** ([criteria.py](../../../app/ui/tabs/criteria.py)) métricas/resumo direto de cobertura (`Critérios Cobertos`, `Sem Vínculo`, `Com Falha/Bloqueio`) antes do expander, tornando a prontidão do ciclo visível imediatamente.
  - Em [evidences.py](../../../app/ui/tabs/evidences.py), evitar duplicar `{tid}_` no `file_name` do `st.download_button` quando `filename` já iniciar com `f"{tid}_"`, e usar `ev.get("id", idx)` na `key` do botão de download.
  - Em [QaGovernance.py](../../../QaGovernance.py), passar explicitamente `available_cycles=st.session_state.get("available_cycles")` para `render_execution_tab`.

## Risks / Trade-offs

- **[Chamada de `st.rerun()` dentro de `render_evidence_uploader` em testes legados de `export.py`]** → Mitigado exibindo a flash message antes/junto do rerun e validando todos os `AppTest` existentes (`test_export_tab_non_empty_tests_and_graceful_degradation`, `test_execution_tab_filters_quick_execution_bug_shortcut_and_evidence_uploader`) para confirmar que `st.success` continua visível após o `st.rerun()` automático do `AppTest`.
- **[Sobrescrita acidental de seleção local em `multiselect` se outro evento disparar rerun]** → Mitigado comparando `sig_key` exclusivamente contra o estado do servidor (`links` / `df_testes`): enquanto o servidor não muda, `sig_key == server_signature` e a seleção local do usuário não é tocada.
