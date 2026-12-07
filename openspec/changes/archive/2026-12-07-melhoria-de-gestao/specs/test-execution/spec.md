## MODIFIED Requirements

### Requirement: Fluxo ágil de execução, observações, registro de falha e evidência direta
O sistema MUST fornecer filtros práticos na aba Execução (módulo, status, busca textual e sem vínculo), execução rápida com visualização clara e com quebra automática de linha para títulos, módulos, passos e resultados esperados longos, atualização direta de `Status` e `Observacao`, atalho para registrar bug em falhas e upload direto de evidências vinculado ao caso.

#### Scenario: Exibição legível de caso de teste com título e passos longos na Execução Rápida
- **WHEN** o usuário seleciona na Execução Rápida um caso de teste com título extenso, módulo longo, múltiplos passos ou resultado esperado longo
- **THEN** os detalhes do caso são exibidos com quebra automática de linha legível (sem rolagem horizontal forçada) e o contexto completo permanece visível acima dos campos de execução

#### Scenario: Filtragem e atualização rápida de status e observação
- **WHEN** o usuário filtra os casos por módulo, status ou texto, seleciona um `CT-XXX` no painel de execução rápida, altera o `Status` e registra uma `Observacao`
- **THEN** o registro correspondente é atualizado de forma segura no Supabase sem apagar os demais casos filtrados da grade

#### Scenario: Atalho para reportar bug a partir de caso com falha
- **WHEN** o usuário marca um caso de teste como `"Falha"` ou `"Bloqueado"` e aciona o atalho de registro de falha
- **THEN** o sistema permite criar o bug vinculado ao módulo e contexto do caso de teste com feedback claro de sucesso

#### Scenario: Upload de evidência diretamente na aba Execução
- **WHEN** o usuário anexa uma imagem válida para o caso selecionado diretamente na aba Execução
- **THEN** o sistema valida a imagem antes do envio, salva no Supabase Storage e registra o vínculo na tabela `evidencias` sem exigir navegação manual para a aba Exportar
