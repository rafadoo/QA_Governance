# Design: Auditoria Técnica e Arquitetura Modular — QA Governance

## Context

Atualmente, todo o sistema reside em um único arquivo monolítico ([QaGovernance.py](../../../QaGovernance.py), 421 linhas), misturando configuração do cliente Supabase, controle de sessão/autenticação, geração de PDF com chamadas diretas ao banco e HTTP, gráficos Plotly e cinco abas de interface Streamlit. Essa estrutura dificulta testes unitários (inclusive `pytest` não está instalado em `./venv`), propaga bugs de estado entre abas (ex.: `fig_pie`/`fig_bar` usados na aba Exportar e bloco de bugs vazando da aba Dashboard) e expõe o sistema a perda de dados por exclusão em lote antes da reinserção.

Veja [proposal.md](proposal.md) para a lista completa de problemas identificados e motivação.

## Goals / Non-Goals

**Goals:**
- Preservar `streamlit run QaGovernance.py` como ponto de entrada único da aplicação.
- Separar responsabilidades em camadas coesas e testáveis (`config`, `repositories`, `services`, `ui`), permitindo testar regras de negócio e geração de PDF sem servidor Streamlit ou banco ativo.
- Eliminar riscos de perda de dados (`delete + insert`), crashes por `NaN`/`NameError`/Unicode e vazamento de estado entre ciclos.
- Estabelecer tratamento de erros consistente para Supabase (PostgREST + Storage) e downloads HTTP, com logging estruturado.
- Preparar o `./venv` com `pytest` para sustentar evolução contínua nas sprints de desenvolvimento.

**Non-Goals:**
- Reescrever a interface fora do Streamlit ou alterar o banco para outro provedor diferente do Supabase.
- Introduzir novas integrações externas com APIs REST de Jira/Azure neste ciclo (apenas consolidar o rastreio por `id_externo` e `status_integracao` já existente).
- Alterar tabelas no Supabase sem script/aprovação explícita (mudanças que exijam DDL no banco ficam documentadas para coordenação).

## Decisions

### 1. Estrutura modular sob `app/` mantendo `QaGovernance.py` como entrypoint
- **Decisão:** Extrair módulos para um pacote `app/` (`app/config.py`, `app/supabase_client.py`, `app/repositories/`, `app/services/`, `app/ui/`) e manter `QaGovernance.py` apenas orquestrando configuração de página, inicialização, login, barra lateral e chamada das abas.
- **Alternativas consideradas:** Manter tudo em `QaGovernance.py` apenas reorganizando funções; rejeitada porque chamadas top-level do Streamlit impedem importação limpa em testes unitários.

### 2. Sincronização não destrutiva em Critérios e Casos de Teste
- **Decisão:** Em vez de `delete().eq("exec_id", exec_id)` seguido de `insert` linha a linha, normalizar `NaN`/`None` no DataFrame editado, validar unicidade de `ID` (`CA-XXX`/`CT-XXX`) e comparar registros atuais vs. editados (inserir novos, atualizar modificados e excluir apenas os removidos), preferencialmente encapsulado em função de repositório com validação prévia.
- **Alternativas consideradas:** Usar `upsert` direto sem detectar exclusões; rejeitada porque `st.data_editor(..., num_rows="dynamic")` permite ao usuário excluir linhas na grade.
- **Trade-off:** Sem suporte a transações multi-statement nativas via PostgREST simples, validar tudo em memória *antes* de qualquer escrita e executar `upsert` antes de `delete` de removidos reduz drasticamente a janela de perda de dados (ou usar RPC SQL futura no Supabase para atomicidade total).

### 3. Autenticação segura compatível com a base atual
- **Decisão:** Substituir a comparação em texto plano (`eq("senha", pw)`) por verificação de hash (`hashlib.scrypt` padrão da stdlib ou `bcrypt`) no serviço de autenticação, removendo `senha` antes de salvar o dicionário em `st.session_state["user"]`.
- **Alternativas consideradas:** Migração imediata para Supabase Auth (`supabase.auth.sign_in_with_password`); é a opção ideal em produção, mas exige migração prévia dos usuários cadastrados na tabela customizada `usuarios`.
- **Risco / Mitigação:** Registros legados em `usuarios` com senha ainda em texto plano podem falhar após ativação de hash → prever estratégia de migração assistida (re-hash no primeiro login ou script administrativo único em `./venv` após aprovação).

### 4. Desacoplamento do Motor de PDF (`QAReport` / `gerar_pdf_completo`)
- **Decisão:** `gerar_pdf_completo` passará a receber `evs_data` como argumento em vez de consultar `supabase` internamente. A aba de exportação construirá os gráficos `fig_pie` e `fig_bar` sob demanda quando `not df_t.empty` (sem depender de execução prévia da aba Dashboard). Arquivos temporários (gráficos e evidências) serão gerenciados com `try/finally`. Para Unicode no `fpdf2`, configurar fonte TTF compatível (ex.: DejaVuSans empacotada) com fallback seguro de sanitização.

### 5. Tratamento de valores `NaN` e estado de sessão entre ciclos
- **Decisão:** Criar helper puro `is_blank(value)` usando `pd.isna(value)` antes de converter para `str`, corrigindo o bug em `status_integracao` e nas células vazias dos editores. Vincular `pdf_final` ao `exec_id` ativo (ex.: `st.session_state["pdf_final"] = {"exec_id": exec_id, "bytes": ...}`) ou limpar ao trocar `exec_id`.

## Risks / Trade-offs

- **[Sem transações nativas no PostgREST]** → Validar integridade e sanitizar dados em memória antes de enviar operações, executando `upsert`/`update` antes de remover linhas deletadas; registrar falhas para retry sem apagar todo o ciclo.
- **[Fonte TTF para fpdf2 no ambiente Linux/Streamlit Cloud]** → Verificar disponibilidade de fonte TTF no sistema ou versionar uma fonte leve (ex.: `DejaVuSans.ttf`) em `assets/fonts/` para garantir portabilidade.
- **[Dependência de banco externo para testes]** → Usar mocks/fakes da interface de repositório para testes unitários rápidos via `./venv/bin/pytest`, mantendo testes de fumaça da UI/PDF independentes de rede.
