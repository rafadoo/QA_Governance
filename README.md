# QA Governance

Sistema web de Governança de QA construído com **Streamlit** e **Supabase** para apoiar ciclos de testes e qualidade durante as **sprints de desenvolvimento**.

## Propósito

Centralizar o acompanhamento de qualidade de cada sprint/ciclo de execução em um único painel, cobrindo:

- Gestão de ciclos de execução (sprints/releases) por usuário ou com visão global (`pode_ver_todos`), selecionados por identificador único, com **clonagem de ciclos anteriores** (cópia de critérios e casos de teste com reset opcional de status/observações).
- Definição e acompanhamento de **Critérios de Aceite** (`CA-XXX`) com criação rápida por **templates e autopreenchimento contextual**, **importação em lote** (CSV, JSON e `.xlsx`) com pré-visualização e resolução de duplicidades, **rastreabilidade N:N** com casos de teste (cobertura/status consolidado e filtro sem vínculo) e sincronização não destrutiva.
- Planejamento e **Execução Ágil de Casos de Teste** (`CT-XXX`) com criação rápida por templates, clonagem no mesmo ciclo ou entre ciclos, importação em lote, filtros por módulo/status/texto/ausência de vínculo, **Execução Rápida** (troca direta de status, observação, associação múltipla de critérios, listagem de evidências e atalho para registrar bug em falhas) e proteção de vínculo com evidências.
- Upload seguro de **evidências visuais** (PNG/JPEG) com validação pré-upload de integridade, assinatura binária/MIME real e limite de tamanho antes do envio ao Supabase Storage, além de **aba dedicada `Evidências`** para consulta por caso/status, visualização ampliada, download seguro e navegação contextual a partir da Execução Rápida.
- **Dashboard** com indicadores de execução por status/módulo e indicadores de defeitos.
- **Gestão de Bugs** com controle de prioridade, ambiente, módulo, status de correção e vínculo de integração externa (Jira/Azure).
- Exportação de **Relatório Executivo em PDF** com suporte UTF-8 completo, sumário, gráficos (`plotly<6` + `kaleido==0.2.1`), critérios, casos de teste e evidências anexadas.

## Stack Tecnológica

Dependências de runtime em [requirements.txt](requirements.txt) e de desenvolvimento/testes em [requirements-dev.txt](requirements-dev.txt), instaladas no ambiente virtual `./venv` (Python `3.12.3`):

| Biblioteca | Versão instalada (`./venv`) | Papel no projeto |
|---|---|---|
| `streamlit` | `1.68.0` | Interface web interativa, formulários, `data_editor`, abas e sessão |
| `pandas` | `3.1.2` | Manipulação tabular e sanitização de ciclos, critérios, testes e bugs |
| `plotly` | `5.24.1` | Gráficos interativos de pizza e barras no dashboard (faixa `<6.0.0` compatível com `kaleido==0.2.1`) |
| `kaleido` | `0.2.1` | Exportação estática de gráficos Plotly para PNG (uso no PDF) |
| `fpdf2` | `2.9.0` | Geração do relatório executivo em PDF (`QAReport`) |
| `supabase` | `2.34.1` | Persistência no PostgreSQL (PostgREST) e upload no Supabase Storage |
| `requests` | `2.34.2` | Download das imagens de evidência para incorporação no PDF |
| `openpyxl` | `3.1.5` | Leitura de planilhas `.xlsx` na importação em lote de critérios e casos de teste |
| `pillow` | `13.0.0` | Validação pré-upload de assinatura/integridade de imagens PNG e JPEG |
| `pytest` / `pytest-mock` | `9.2.0` / `3.17.0` | Suíte de testes unitários e de interface (`AppTest`) |

## Estrutura do Repositório

```text
.
├── QaGovernance.py              # Entrypoint Streamlit (configuração, sessão e orquestração das abas)
├── app/
│   ├── config.py                # Constantes de domínio, opções e esquemas de colunas
│   ├── supabase_client.py       # Leitura segura de st.secrets e wrapper de erros de API
│   ├── repositories/            # Acesso a dados Supabase (auth, cycles, criteria, tests, links, bugs, evidence)
│   ├── services/                # Regras puras (qa_logic, importers, media_validation, charts, pdf_report)
│   └── ui/                      # Login, sidebar, componentes compartilhados e abas (dashboard, criteria, execution, evidences, export, bugs)
├── assets/fonts/                # Fontes DejaVuSans TTF para suporte Unicode completo no PDF
├── migrations/                  # Scripts SQL de migração para o Supabase/PostgreSQL (ex.: 001_criterio_caso_vinculos.sql)
├── tests/                       # Testes unitários, mocks de repositório e AppTest Streamlit
├── pyproject.toml               # Configuração do pytest
├── requirements.txt             # Dependências de produção
├── requirements-dev.txt         # Dependências de testes (pytest, pytest-mock)
├── GEMINI.md                    # Regras do projeto (uso do ./venv e fluxo SDD)
├── README.md                    # Documentação geral do projeto
└── openspec/                    # Especificações vivas e propostas de mudança (OpenSpec)
```

## Modelo de Dados Esperado no Supabase

Esquema inferido a partir das consultas nos repositórios em `app/repositories/`, complementado pelo script de migração SQL versionado em [migrations/001_criterio_caso_vinculos.sql](migrations/001_criterio_caso_vinculos.sql):

- **Tabelas PostgreSQL:**
  - `usuarios`: `id`, `nome`, `email`, `senha`, `pode_ver_todos`
  - `execucoes`: `id`, `user_id`, `titulo`, `data`
  - `criterios`: `id`, `exec_id`, `crit_id`, `funcionalidade`, `descricao`, `tipo`, `prioridade`, `responsavel`, `status` (com `UNIQUE (exec_id, crit_id)`)
  - `casos_teste`: `id`, `exec_id`, `test_id`, `funcionalidade`, `titulo`, `passos`, `esperado`, `status`, `observacao` (com `UNIQUE (exec_id, test_id)`)
  - `criterio_caso_vinculos`: `id`, `exec_id`, `crit_id`, `test_id`, `created_at` (rastreabilidade N:N com FKs compostas `ON DELETE CASCADE`, `UNIQUE (exec_id, crit_id, test_id)` e RLS, criada via [001_criterio_caso_vinculos.sql](migrations/001_criterio_caso_vinculos.sql))
  - `evidencias`: `id`, `exec_id`, `test_id`, `caminho`, `data`
  - `bugs`: `id`, `exec_id`, `titulo`, `descricao`, `aplicacao`, `ambiente`, `prioridade`, `funcionalidade`, `status`, `id_externo`, `status_integracao`
- **Storage Bucket:**
  - `evidencias` (bucket público ou com URL pública via `get_public_url`, armazenando arquivos no padrão `{exec_id}/{test_id}_{filename_sanitizado}`).

### Segurança e Migração de Senhas

- A verificação de login em `app/repositories/auth_repo.py` utiliza hash `scrypt` com salt aleatório (`scrypt$<salt>$<digest>`) e nunca armazena o campo `senha` em `st.session_state["user"]`.
- Usuários legados na tabela `usuarios` que ainda possuam senha em texto plano têm o hash atualizado automaticamente no primeiro login bem-sucedido (caso a policy de RLS permita `update` na tabela `usuarios`).

## Pré-requisitos, Execução e Testes

1. **Configurar os Secrets do Streamlit** (arquivo `.streamlit/secrets.toml`, não versionado):

   ```toml
   SUPABASE_URL = "https://<seu-projeto>.supabase.co"
   SUPABASE_KEY = "<sua-chave-supabase>"
   ```

2. **Aplicar migração SQL de rastreabilidade N:N no Supabase (obrigatório antes do uso da tabela `criterio_caso_vinculos`):**

   Execute o script idempotente [migrations/001_criterio_caso_vinculos.sql](migrations/001_criterio_caso_vinculos.sql) no **SQL Editor** do projeto Supabase (ou via Supabase CLI) para garantir as constraints `UNIQUE` compostas em `criterios` e `casos_teste`, criar `public.criterio_caso_vinculos` com FKs compostas (`ON DELETE CASCADE`), índices e política RLS.

3. **Utilizar sempre o ambiente virtual local `./venv`:**

   ```bash
   # Instalar dependências de runtime e testes
   ./venv/bin/pip install -r requirements.txt -r requirements-dev.txt

   # Executar a suíte de testes automatizados
   ./venv/bin/pytest -v

   # Verificar sintaxe dos arquivos Python
   ./venv/bin/python -m py_compile QaGovernance.py

   # Executar a aplicação
   ./venv/bin/streamlit run QaGovernance.py
   ```

## Fluxo de Desenvolvimento (Spec-Driven Development)

Conforme definido em [GEMINI.md](GEMINI.md), alterações estruturais e novas funcionalidades seguem o fluxo **OpenSpec**:

1. Documentar ou revisar os requisitos atuais em `openspec/specs/`.
2. Criar uma proposta em `openspec/changes/<nome-da-mudanca>/` contendo `proposal.md`, especificações delta e `tasks.md`.
3. Aguardar aprovação explícita antes de modificar arquivos `.py`.
4. Implementar conforme `tasks.md` e validar com `./venv/bin/pytest`.
