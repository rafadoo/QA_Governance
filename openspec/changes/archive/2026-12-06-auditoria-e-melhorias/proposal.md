# Proposal: Auditoria Técnica e Plano de Melhorias — QA Governance

## Why

A auditoria do código-fonte ([QaGovernance.py](../../../QaGovernance.py), 421 linhas) e do ambiente `./venv` identificou falhas críticas de integridade de dados, bugs de renderização/execução, vulnerabilidades de autenticação, ausência de tratamento de erros em chamadas externas (Supabase e HTTP) e acoplamento monolítico que dificulta a evolução do sistema para apoiar as sprints de desenvolvimento. Além disso, o projeto ainda não possui suíte de testes automatizados (`pytest` não está instalado em `./venv`).

## What Changes

- **Correção de bugs críticos e integridade de dados:**
  - Substituir o padrão destrutivo `delete().eq("exec_id", ...)` + `insert()` linha a linha em `criterios` e `casos_teste` por estratégia segura de sincronização/upsert por diff, evitando perda total de dados em falhas parciais e erros de serialização JSON com `NaN`.
  - Corrigir o bug em `status_integracao` de bugs onde `float('nan')` em `id_externo` é avaliado como truthy (`"nan"`), marcando incorretamente bugs sem vínculo externo como `"Integrado"`.
  - Corrigir a falha de atualização da coluna `funcionalidade` ao editar bugs na aba `"Bugs"`.
  - Corrigir a indentação do bloco `"Indicadores de Defeitos"` (atualmente fora de `with tabs[0]:`) para que seja exibido apenas na aba `"Dashboard"`.
  - Corrigir `NameError` ao gerar PDF em ciclos sem casos de teste (`fig_pie`/`fig_bar` indefinidos) e invalidar `st.session_state["pdf_final"]` ao trocar de ciclo ativo.
- **Robustez no motor de PDF e Storage:**
  - Garantir suporte a caracteres UTF-8/Unicode no `fpdf2` (evitando `FPDFUnicodeEncodingException` com fonte `helvetica`), quebra de linha automática em títulos longos e verificação de espaço antes de inserir imagens.
  - Garantir exclusão de todos os arquivos temporários (`t1`, `t2` e `tmp_path`) via `try/finally` ou contexto seguro, validar `response.raise_for_status()` / `Content-Type` no download de evidências e sanitizar nomes de arquivos enviados ao Supabase Storage.
- **Segurança, validação e tratamento de erros:**
  - **BREAKING (autenticação):** Migrar a verificação de senha em texto plano (`usuarios.senha`) para verificação via hash seguro ou Supabase Auth, removendo dados sensíveis do `st.session_state["user"]`.
  - Posicionar `st.set_page_config` como primeira chamada Streamlit, remover bare `except:` em `get_next_auto_id` e PDF, adicionar tratamento padronizado de exceções nas operações do Supabase/Storage e validar campos obrigatórios nos formulários de login, novo ciclo, critérios, testes e bugs.
  - Selecionar ciclos na barra lateral por `id` único (usando `format_func`) em vez de título, evitando colisões entre sprints com nomes iguais.
- **Organização de código e testabilidade para sprints:**
  - Modularizar `QaGovernance.py` separando configuração, camada de acesso a dados (repositórios Supabase), regras de negócio/serviços (geração de IDs, cálculo de integração, motor de PDF desacoplado de queries) e componentes de UI por aba.
  - Eliminar a consulta duplicada à tabela `bugs`, adicionar ordenação determinística nas queries e preparar `./venv` com `pytest` para validar regras puras e regressões a cada sprint.

## Capabilities

### New Capabilities

<!-- Nenhuma nova capacidade funcional de produto neste ciclo de auditoria; o foco é consolidar, corrigir e estruturar as capacidades existentes. -->

### Modified Capabilities

- `auth-and-cycles`: Autenticação segura sem armazenamento de senha na sessão, posicionamento correto de `st.set_page_config`, validação de entrada, seleção de ciclo por `id` e tratamento de erros de conexão.
- `acceptance-criteria`: Sincronização não destrutiva de critérios, sanitização de `NaN`/`None`, validação de IDs e tratamento de erros na persistência.
- `test-execution`: Sincronização não destrutiva de casos de teste, proteção contra `NaN`, ordenação consistente e proteção de vínculos com evidências.
- `evidence-and-pdf-reporting`: Sanitização de upload no Storage, independência de `fig_pie`/`fig_bar` em ciclos vazios, suporte Unicode no PDF, limpeza garantida de arquivos temporários e invalidação de PDF em cache ao trocar de ciclo.
- `bug-tracking`: Tratamento correto de `NaN` no cálculo de `status_integracao`, inclusão de `funcionalidade` na atualização, validação de campos obrigatórios e remoção de consulta duplicada.
- `qa-dashboard`: Restrição da seção `"Indicadores de Defeitos"` exclusivamente à aba `"Dashboard"`, suporte visual ao status `"N/A"` em `CORES_GRAF` e estado vazio explícito quando não há casos de teste.

## Impact

- **Código Python:** Refatoração estrutural de `QaGovernance.py` para entrypoint enxuto + módulos dedicados (`app/` ou `src/`), mantendo compatibilidade com `streamlit run QaGovernance.py`.
- **Banco de Dados (Supabase):** Compatível com o esquema atual para quase todas as melhorias; a migração de senha em texto plano em `usuarios` exigirá estratégia de transição/compatibilidade de hash ou adoção do Supabase Auth.
- **Dependências (`requirements.txt` e `./venv`):** Inclusão de `pytest` (e opcionalmente biblioteca de hashing de senha caso não se adote Supabase Auth nativo) e fonte TTF Unicode ou configuração de fonte no `fpdf2`.
- **Restrição SDD:** Nenhum arquivo `.py` será modificado antes da revisão e aprovação explícita desta proposta.
