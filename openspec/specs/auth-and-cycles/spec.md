# Autenticação e Gestão de Ciclos

## Purpose

Controla a inicialização do cliente Supabase, a autenticação de usuários na aplicação Streamlit e a criação e seleção de ciclos de execução de QA que estruturam os dados de cada sprint.

## Requirements

### Requirement: Inicialização de conexão com Supabase
O sistema MUST configurar a página Streamlit (`st.set_page_config`) antes de qualquer outro comando de interface, ler `SUPABASE_URL` e `SUPABASE_KEY` de `st.secrets` e inicializar o cliente Supabase tratando falhas de configuração separadamente de falhas inesperadas de cliente, exibindo erro claro e interromper a execução com `st.stop()`.

#### Scenario: Credenciais configuradas nos Secrets
- **WHEN** o aplicativo inicia com `SUPABASE_URL` e `SUPABASE_KEY` válidos em `st.secrets`
- **THEN** o cliente Supabase é criado e o fluxo segue para a verificação de sessão do usuário

#### Scenario: Credenciais ausentes ou inválidas na inicialização
- **WHEN** `SUPABASE_URL` ou `SUPABASE_KEY` não estão definidos em `st.secrets`
- **THEN** o sistema exibe a mensagem de erro solicitando configuração das chaves e interrompe a execução com `st.stop()`

#### Scenario: Erro inesperado ao instanciar cliente Supabase
- **WHEN** `create_client` lança exceção apesar das chaves estarem presentes
- **THEN** o sistema exibe mensagem específica de falha de inicialização do cliente e registra detalhes em log técnico

### Requirement: Autenticação por e-mail e senha
O sistema MUST exigir login quando `st.session_state["user"]` for `None`, validar que e-mail e senha não estão vazios, autenticar via método seguro (hash verificado ou Supabase Auth, nunca comparando nem armazenando senha em texto plano em `st.session_state["user"]`) e tratar erros de comunicação com o Supabase.

#### Scenario: Login com credenciais válidas
- **WHEN** o usuário informa e-mail e senha válidos correspondentes a um registro em `usuarios` e aciona `"Acessar"`
- **THEN** o sistema grava `st.session_state["user"]` com os atributos necessários (`id`, `nome`, `email`, `pode_ver_todos`) sem expor `senha` e reexecuta a página

#### Scenario: Login com credenciais inválidas
- **WHEN** a verificação falha para o e-mail e senha informados
- **THEN** o sistema exibe `"Acesso negado."` e mantém o usuário bloqueado na tela de login

#### Scenario: Tentativa de login com campos vazios
- **WHEN** o usuário aciona `"Acessar"` sem preencher e-mail ou senha
- **THEN** o sistema exibe aviso de validação e não executa consulta ao Supabase

#### Scenario: Falha de rede ou serviço durante o login
- **WHEN** a autenticação falha por erro de conexão ou API do Supabase
- **THEN** o sistema exibe mensagem amigável de indisponibilidade sem expor stack trace ao usuário final

### Requirement: Encerramento de sessão
O sistema MUST disponibilizar na barra lateral a identificação do nome do usuário autenticado e um botão `"Sair"` que limpa o usuário da sessão.

#### Scenario: Logout pela barra lateral
- **WHEN** o usuário autenticado clica em `"Sair"`
- **THEN** `st.session_state["user"]` é definido como `None` e a interface retorna à tela de login

### Requirement: Criação de ciclos de execução de QA
O sistema MUST validar que o título do novo ciclo não é vazio ou composto apenas de espaços antes de inserir na tabela `execucoes` com `user_id`, `titulo`, data `YYYY-MM-DD` e metadados opcionais (`projeto`, `status_ciclo` padrão `"Em Andamento"` e `descricao`), garantindo retrocompatibilidade caso as colunas opcionais ainda não existam no banco.

#### Scenario: Criação de ciclo pelo formulário lateral
- **WHEN** o usuário preenche `"Título do Novo Ciclo"` válido e envia `"Criar Ciclo"`
- **THEN** um novo registro é inserido em `execucoes` com o `id` do usuário logado e a página é recarregada

#### Scenario: Criação de ciclo com projeto e descrição pela barra lateral
- **WHEN** o usuário preenche `"Título do Novo Ciclo"` válido, informa opcionalmente projeto, status inicial e descrição e envia `"Criar Ciclo"`
- **THEN** um novo registro é inserido em `execucoes` com o `id` do usuário logado e os metadados informados, exibindo confirmação visual e recarregando a página

#### Scenario: Criação de ciclo com título em branco
- **WHEN** o usuário envia `"Criar Ciclo"` com título vazio ou apenas espaços
- **THEN** o sistema exibe aviso solicitando um título válido e não insere registro no banco

#### Scenario: Criação de ciclo em banco sem migração de metadados aplicada
- **WHEN** o usuário cria um ciclo enquanto a tabela `execucoes` possui apenas as colunas básicas (`user_id`, `titulo`, `data`)
- **THEN** o sistema realiza fallback seguro persistindo os campos básicos e orienta sobre a migração opcional sem falhar a criação

### Requirement: Listagem e seleção de ciclo ativo com escopo por perfil
O sistema MUST listar os ciclos da tabela `execucoes` em ordem determinística priorizando ciclos mais recentes e ativos, oferecendo busca textual e filtro por status/arquivamento na barra lateral, aplicando filtro por `user_id` quando `pode_ver_todos` for falso, selecionando o ciclo pelo seu `id` único e exibindo seu título completo e metadados de forma legível sem cortes silenciosos.

#### Scenario: Usuário com visão restrita aos próprios ciclos
- **WHEN** `user["pode_ver_todos"]` é falso
- **THEN** a consulta em `execucoes` aplica `.eq("user_id", user["id"])` e popula o seletor `"Ciclo Ativo"` (ou `["Nenhum"]` se vazio)

#### Scenario: Usuário com permissão global de visualização
- **WHEN** `user["pode_ver_todos"]` é verdadeiro
- **THEN** todos os ciclos da tabela `execucoes` são exibidos no seletor `"Ciclo Ativo"`

#### Scenario: Ordenação e filtragem de ciclos na barra lateral
- **WHEN** existem ciclos ativos e arquivados em `execucoes` acessíveis ao usuário
- **THEN** o seletor lateral exibe os ciclos ativos mais recentes primeiro e permite filtrar por busca textual ou incluir ciclos arquivados

#### Scenario: Exibição legível de título longo de projeto ou ciclo
- **WHEN** o ciclo selecionado possui título extenso que ultrapassa a largura do seletor lateral
- **THEN** o sistema exibe resumo contextual e garante a apresentação integral e legível do título e metadados do ciclo no conteúdo principal

#### Scenario: Seleção inequívoca entre ciclos de mesmo título
- **WHEN** existem dois ciclos diferentes com o mesmo título na listagem
- **THEN** o seletor identifica cada ciclo pelo seu `id` único e carrega os dados correspondentes ao registro selecionado

### Requirement: Clonagem de ciclo de execução anterior
O sistema MUST permitir clonar um ciclo acessível para criar um novo ciclo com título validado, copiando seus critérios de aceite, casos de teste e vínculos N:N entre critérios e casos (com opção explícita para resetar `Status` para `"Pendente"` e limpar `Observacao`), mantendo evidências desvinculadas por padrão.

#### Scenario: Clonagem de ciclo com reset de execução para nova sprint
- **WHEN** o usuário seleciona um ciclo de origem, informa um título válido para o novo ciclo e aciona a clonagem com reset de status habilitado
- **THEN** um novo ciclo é criado em `execucoes`, todos os critérios e casos de teste do ciclo de origem são copiados para o novo `exec_id` com `Status` `"Pendente"` e `Observacao` vazia, e nenhuma evidência antiga é vinculada

#### Scenario: Clonagem de ciclo preservando rastreabilidade N:N
- **WHEN** o usuário clona um ciclo que possui critérios, casos de teste e vínculos N:N entre eles
- **THEN** o novo ciclo recebe cópias dos critérios, casos de teste e respectivos vínculos em `criterio_caso_vinculos`, com `Status` resetado conforme selecionado e sem evidências antigas

#### Scenario: Tentativa de clonar ciclo com título vazio
- **WHEN** o usuário aciona a clonagem de ciclo com título vazio ou apenas espaços
- **THEN** o sistema exibe aviso de validação e não cria ciclo nem copia registros filhos

#### Scenario: Falha parcial ao clonar registros filhos de um ciclo
- **WHEN** ocorre erro de persistência durante a cópia de critérios, casos ou vínculos após criar o novo ciclo
- **THEN** o sistema registra o erro, informa claramente o usuário e executa compensação removendo registros parciais sem falhar silenciosamente

### Requirement: Edição de metadados e ciclo de vida do projeto ou ciclo
O sistema MUST permitir editar título, nome do projeto, status do ciclo (`"Planejamento"`, `"Em Andamento"`, `"Concluído"`, `"Arquivado"`) e descrição do ciclo ativo diretamente na gestão de ciclos, validando título não vazio e invalidando o cache de relatório PDF quando o ciclo alterado corresponder ao cache em sessão.

#### Scenario: Atualização de status e descrição do ciclo ativo
- **WHEN** o usuário altera o projeto, status para `"Concluído"` ou descrição do ciclo ativo e confirma o salvamento
- **THEN** os novos metadados são persistidos em `execucoes`, o cache do PDF do ciclo é invalidado e a interface recarrega exibindo o estado atualizado

#### Scenario: Tentativa de salvar ciclo com título vazio
- **WHEN** o usuário tenta atualizar os metadados do ciclo ativo deixando o título vazio ou apenas espaços
- **THEN** o sistema exibe aviso de validação e preserva os dados anteriores no banco
