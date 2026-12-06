# Spec Delta — `evidence-and-pdf-reporting` (`ux-produtividade-qa`)

## MODIFIED Requirements

### Requirement: Upload e vínculo de evidências em nuvem
O sistema MUST exigir que `df_t` possua ao menos um caso de teste selecionado (`target` válido), validar antes do envio ao Supabase Storage que o arquivo é uma imagem íntegra em formato permitido (`PNG` ou `JPEG` verificado por assinatura binária/decodificação e MIME type compatível dentro do limite de tamanho configurado), sanitizar o nome do arquivo para `{exec_id}/{test_id}_{nome_sanitizado}` no bucket `"evidencias"` e tratar erros do Storage ou da tabela `evidencias`.

#### Scenario: Upload e registro de imagem com sucesso
- **WHEN** o usuário seleciona um caso de teste válido, carrega uma imagem PNG ou JPEG íntegra dentro do limite de tamanho e confirma o vínculo
- **THEN** o arquivo sanitizado é enviado ao bucket `"evidencias"`, a URL pública é obtida, um registro é inserido em `evidencias` e `"Evidência salva no Storage!"` é exibido

#### Scenario: Tentativa de upload de arquivo inválido, corrompido ou MIME incompatível
- **WHEN** o usuário envia um arquivo vazio, acima do limite permitido, com conteúdo não reconhecido como PNG/JPEG ou com MIME type incompatível (mesmo renomeado para `.png`/`.jpg`)
- **THEN** o sistema rejeita o arquivo com mensagem clara de validação antes de qualquer chamada ao Supabase Storage e sem gravar registro em `evidencias`

#### Scenario: Tentativa de upload sem casos de teste no ciclo
- **WHEN** o ciclo não possui casos de teste cadastrados
- **THEN** o sistema desabilita ou bloqueia o vínculo de evidência com orientação clara e não envia arquivo com prefixo `None_`

#### Scenario: Falha no upload para o Storage ou gravação em tabela
- **WHEN** o Supabase Storage ou PostgREST retorna erro durante o envio da evidência
- **THEN** o sistema exibe mensagem de erro específica sem exibir confirmação falsa de sucesso
