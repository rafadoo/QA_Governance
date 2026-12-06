# Design: Melhoria de UX e Produtividade no QA Governance (`ux-produtividade-qa`)

## Context

A aplicação já está modularizada em camadas (`app/config.py`, `app/services/`, `app/repositories/`, `app/ui/`), persistindo dados no Supabase (`execucoes`, `criterios`, `casos_teste`, `evidencias`, `bugs` e bucket `"evidencias"`) e gerando PDFs executivos com `fpdf2` + gráficos estáticos via `plotly>=5.24.0,<6.0.0` e `kaleido==0.2.1`. Veja [proposal.md](proposal.md) para a motivação completa.

## Goals / Non-Goals

**Goals:**
- Acelerar criação, clonagem, importação em lote e execução diária de critérios, casos de teste e ciclos mantendo 100% de compatibilidade com Python 3.13, Streamlit, `kaleido==0.2.1` e geração de PDF.
- Manter regras de parsing, templates, autopreenchimento, resolução de duplicidades, clonagem e validação de imagem como funções puras e testáveis na camada `app/services/`.
- Preservar integridade de dados (nunca deletar registros ocultos por filtro nem enviar arquivos inválidos ao Supabase Storage).

**Non-Goals:**
- Alterar o esquema de tabelas ou exigir migrações DDL no PostgreSQL do Supabase.
- Substituir o Streamlit `st.data_editor` ou alterar a engine de gráficos/PDF (`plotly<6` + `kaleido==0.2.1` + `fpdf2`).

## Decisions

### 1. Templates e autopreenchimento contextual sem estado extra em banco
- **Decisão:** Declarar catálogos de templates em [app/config.py](../../../app/config.py) (`CRITERIA_TEMPLATES`, `TEST_TEMPLATES`) e calcular sugestões contextuais (`suggest_recent_defaults`) em [app/services/qa_logic.py](../../../app/services/qa_logic.py) diretamente a partir das linhas existentes no ciclo ativo (`Funcionalidade`, `Tipo`, `Prioridade`, `Responsavel`).
- **Alternativas consideradas:** Persistir preferências do usuário em nova tabela no Supabase; rejeitada para evitar dependência de DDL e latência extra de rede.

### 2. Execução ágil segura com filtros (proteção contra exclusão acidental)
- **Decisão:** Em [app/repositories/base.py](../../../app/repositories/base.py), `sync_child_records` exclui qualquer chave ausente no `DataFrame` enviado. Passar um `DataFrame` filtrado diretamente para `save_tests` apagaria os casos ocultos pelo filtro. Portanto:
  1. A **Execução Rápida** (seleção de caso focado, troca imediata de `Status`, registro de `Observacao`, atalho para bug e upload direto de evidência) executará atualização direcionada por `test_id` (`update_test_execution` no repositório), sem tocar nos demais casos do ciclo.
  2. Quando houver filtros aplicados na visualização tabular da aba Execução, alterações na tabela filtrada serão mescladas por `ID` sobre o conjunto completo `df_testes` antes de chamar `save_tests` (ou a edição em grade exibirá claramente o conjunto completo enquanto o painel rápido opera sobre os itens filtrados), impedindo qualquer deleção acidental de registros ocultos.
- **Alternativas consideradas:** Desabilitar filtros quando houver editor tabular; rejeitada porque filtrar casos pendentes/com falha por módulo é essencial para agilidade na execução diária.

### 3. Clonagem de casos de teste e clonagem compensável de ciclos
- **Decisão:**
  - **Casos de teste:** Função pura em `app/services/qa_logic.py` prepara os clones gerando novos `CT-XXX` sequenciais sem colidir com os IDs do ciclo destino (`compute_next_auto_id` iterativo), aplicando política explícita de reset (`Status="Pendente"`, `Observacao=""`) ou preservação.
  - **Ciclos (`clone_cycle` em `app/repositories/cycles_repo.py`):** Cria o novo registro em `execucoes` obtendo o novo `exec_id`, lê critérios e casos de teste do ciclo origem e insere em lote no destino. Caso a cópia dos registros filhos falhe, executa compensação removendo o ciclo recém-criado em `execucoes` antes de propagar `RepositoryError`. Evidências não são clonadas por padrão para evitar acoplamento cruzado de URLs/arquivos antigos no Storage.
- **Alternativas consideradas:** Criar RPC SQL no Supabase para transação atômica; rejeitada por exigir acesso administrativo ao banco fora do repositório Python (pode ser adotada futuramente sem mudar a interface do repositório).

### 4. Importação em lote (CSV, JSON e `.xlsx`) com pré-visualização e resolução de duplicidades
- **Decisão:** Criar módulo puro `app/services/importers.py` responsável por detectar extensão, fazer parsing resiliente (CSV com detecção de delimitador `,`/`;` e encoding `utf-8-sig`/`latin-1`; JSON lista ou objeto com chave `items`/`data`; `.xlsx` via `openpyxl`), mapear cabeçalhos case-insensitive/sem acento para o esquema canônico, validar campos obrigatórios por linha e retornar um resultado estruturado para pré-visualização antes de qualquer escrita.
- **Resolução de duplicidades:** Antes da persistência, aplicar em memória a estratégia escolhida (`"skip"`, `"overwrite"`, `"rename"` para novos `CA-XXX`/`CT-XXX`) e persistir em lote via funções específicas nos repositórios (`import_criteria_batch`, `import_tests_batch`) usando `insert`/`update` sem apagar registros pré-existentes.
- **Dependência:** Adicionar `openpyxl` em [requirements.txt](../../../requirements.txt) para suporte completo a planilhas `.xlsx` (CSV e JSON funcionam independentemente).

### 5. Validação pré-upload de imagem/MIME type e componente compartilhado de evidência
- **Decisão:** Criar `app/services/media_validation.py` (`validate_evidence_image`) chamado por `upload_and_link_evidence` em [app/repositories/evidence_repo.py](../../../app/repositories/evidence_repo.py) **antes** do upload ao bucket `"evidencias"`:
  - Validar tamanho máximo (`EVIDENCE_MAX_BYTES`, ex.: 5 MB) e conteúdo não vazio.
  - Validar assinatura binária + decodificação real via `Pillow` (`Image.open(...).verify()`), aceitando somente `PNG` (`image/png`) e `JPEG` (`image/jpeg`), e rejeitando `content_type` declarado incompatível (ex.: HTML, PDF ou SVG renomeado para `.png`).
  - Extrair um helper de UI reutilizável (ex.: `app/ui/components/evidence_uploader.py` ou função compartilhada) consumido tanto na aba **Execução** quanto na aba **Exportar**, invalidando `st.session_state["pdf_final"]` do ciclo ativo após novos uploads ou mudanças de status para manter o PDF coerente.

## Risks / Trade-offs

- **[Edição tabular com filtro ativo apagar linhas ocultas]** → Mitigado por atualização pontual na execução rápida e merge por `ID` sobre o DataFrame completo (ou bloqueio de exclusão enquanto filtrado).
- **[Falha parcial na clonagem de ciclo via PostgREST sem transação]** → Mitigado por compensação (`delete` do novo `exec_id` recém-criado) em `clone_cycle` e testes unitários simulando falha no meio da operação.
- **[Arquivos `.xlsx` em produção sem `openpyxl`]** → Mitigado adicionando `openpyxl` em `requirements.txt` (pure-Python, compatível com Python 3.13) e tratando `ImportError` com mensagem clara mantendo CSV/JSON ativos.
- **[Cache de PDF desatualizado após alteração rápida de status ou novo upload de evidência]** → Mitigado invalidando `st.session_state["pdf_final"]` sempre que critérios, testes ou evidências do ciclo forem modificados.
