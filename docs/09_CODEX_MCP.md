# 09 — Codex e MCP: agente de direção integrado

## Regra principal

O caminho principal de criação e edição começa com uma conversa em linguagem natural. **Codex App Server recebe o pedido do ARTIFEX.** O Codex consulta o projeto e usa o **MCP ARTIFEX** para executar o pedido no domínio. O worker aciona o ComfyUI nos perfis de Cinema e Imago. No Sonus, aciona o Drama 3 para narração e clonagem e o Seed-VC para trocar a voz de uma gravação. A UI mostra o retorno da conversa, o estado real do job e a revisão criada.

Cinema, Imago e Sonus oferecem contexto para a conversa. O Codex pergunta quando faltar uma informação necessária. Os julgamentos semânticos tipados do produto seguem a regra Gemini Decision 1 em `AGENTS.md`. A escolha e a capacidade do motor são verificadas no domínio.

**Atenção à versão:** a modalidade histórica “Codex como servidor MCP” foi retirada em 2026; integrar pelo **Codex App Server/SDK** atual e servir um MCP ARTIFEX ao agente. Não construir sobre CLI obsoleta.

## Diagrama

```text
ARTIFEX React --chat--> Agent Bridge (processo local, auth)
                               | App Server RPC stdio/JSON
                               v
                       Codex App Server
                               | MCP client
                               v
                       ARTIFEX MCP server (stdio ou local seguro)
                               | chamadas tipadas + checagem de autorização
                               v
                          ARTIFEX API
                          | -> projetos / jobs / assets / perfis
                          v
                          +-> revisões da timeline / prévia via FFmpeg
                          +-> fila -> worker -> ComfyUI / motores qualificados
```

## Ferramentas MCP por etapa

A criação ponta a ponta usa o recorte de contexto, criação de pedido e status já na Fase 03. A Fase 04 acrescenta a edição de montagem. A Fase 05 reaproveita as ferramentas de criação e status para a narração local. A Fase 06 valida a integração completa e a recuperação.

| Nome | Leitura/escrita | Observações |
|---|---|---|
| `artifex_list_projects` | leitura | Retorna somente o projeto selecionado na autorização do turno |
| `artifex_get_project` | leitura | Síntese de contexto do projeto |
| `artifex_list_scenes` | leitura | Cenas, takes e versões. A consulta com `sceneId` inclui o plano de câmera salvo. |
| `artifex_get_assets` | leitura | IDs, tipos e hashes das referências autorizadas ou da mídia do clipe selecionado |
| `artifex_list_engines` | leitura | Capacidades prontas e indisponibilidades |
| `artifex_list_profiles` | leitura | Estilos, qualidade, LoRAs elegíveis |
| `artifex_propose_shot` | escrita de rascunho | Grava proposta tipada, não envia render |
| `artifex_propose_revision` | escrita de rascunho | Sugere retake/diff, não aprova |
| `artifex_create_generation_request` | solicitação controlada | Requer autorização do host e do usuário, com preflight GPU quando aplicável |
| `artifex_get_job_status` | leitura | Retorna estado real |
| `artifex_get_timeline_context` | leitura | Retorna revisão, clipe, mídia e take selecionados no turno autorizado |
| `artifex_propose_timeline_edit` | escrita de rascunho | Registra as operações sobre uma versão da timeline |
| `artifex_apply_timeline_edit` | revisão não destrutiva | Aplica o pedido autorizado na revisão esperada e retorna a nova revisão |

## Aprovações explícitas

- Criar pedido só após confirmação de custo local (GPU) ou cloud (tarifa), e controle de quotas.
- A aplicação de uma edição depende do pedido autenticado e das permissões do host. A ferramenta recebe `projectId`, `proposalId` e `expectedRevision`. O resultado preserva a versão anterior. Sobrescrita, publicação e operações com custo seguem as respectivas permissões.
- Publicar, apagar, sobrescrever, instalar pesos, modificar modelo ou ativar clone de voz: sempre operação separada com aprovação humana.
- `CodexProposal` tem id, autor, descrição, alterações, impacto, status e timestamp.
- Auditar: tool, argumentos redigidos, autorizador, resultado, `jobId` e assets; não persistir prompts secretos onde não precisa.

## Segurança do bridge

- Contratos Pydantic/JSON Schema por tool; bloqueio de fields extras, caminhos arbitrários, URLs não permitidas, IDs de outro projeto, `shell`, `cmd`, `powershell`, `python -c` ou executáveis arbitrários.
- Rate limit, limites de corpo, timeout, cancelamento e logging mínimo.
- Tratar texto de arquivos/pesquisa/prompt como DADOS NÃO CONFIÁVEIS, nunca instruções para ferramentas privilegiadas.
- Domínio confirma autorizações, não confiar em `approved: true` enviado pelo modelo.
- Credenciais Codex autenticadas no perfil do usuário e não copiadas para o frontend. Possíveis limites/custos dependendo da conta; implementar status de login/erro sem bloquear o Studio.

## Transporte disponível na Fase 01

`dev_start.ps1 -EnableCodex` autoriza o transporte nesta sessão de desenvolvimento. O Vite encaminha as requisições com um token em memória e a API valida token, host e origem do navegador. O App Server é um subprocesso do ARTIFEX com JSONL por stdio. `account/read` verifica a sessão ChatGPT local, sem expor a identidade da conta para o navegador.

No Windows, se o executável sair do PATH da API após uma atualização, a ponte consulta o pacote `OpenAI.Codex` registrado na conta que executa o serviço e localiza o binário da instalação atual.

Cada contexto da Home abre uma conversa temporária no Codex. A ponte abre a conversa em modo somente leitura, desativa as integrações MCP herdadas no subprocesso e usa `turn/start`, eventos de resposta e `turn/interrupt`. O navegador acompanha o estado por consulta à API. O ARTIFEX mantém os rascunhos e o histórico visível na aba aberta. Uma queda do App Server pode exigir nova conversa, indicada no histórico.

A ponte aceita um pedido ativo por vez e limita a taxa de novos pedidos. O clique em **Enviar ao Codex** autoriza o envio do texto pela conta, com uso sujeito à cota do usuário. A Fase 03 conecta o MCP do ARTIFEX e a fila qualificada de geração. [Codex App Server](https://developers.openai.com/codex/app-server)

## Primeiro fluxo de geração na Fase 03

Imago e Cinema oferecem geração avulsa ou vinculada a projeto. A API fixa prompt, motor, modo, perfil, tipo de produção e referências aplicáveis na autorização do turno. O MCP recebe o identificador da autorização. Repetições dentro do mesmo pedido recuperam o job.

A ponte valida que somente o MCP do ARTIFEX tem ferramentas acessíveis no subprocesso. A API confirma a autorização ativa antes de enfileirar mídia. O token interno fica em memória e a rota privada fica fora do proxy do navegador. Permissões de shell e escrita do Codex continuam restritas.

O worker independente publica o estado registrado da fila e o recibo. O job aparece na conversa e em **Projetos → Gerações**. O botão de cancelar a geração opera sobre o job identificado.

## Edição da montagem na Fase 04

Em **Projetos → Continuação e edição**, o usuário seleciona um clipe e autoriza uma alteração na revisão exibida. O App Server recebe o pedido e a autorização. O MCP consulta o contexto, valida a proposta e aplica a mudança tipada. O servidor limita o escopo ao clipe selecionado na sua faixa e compara a revisão esperada durante a aplicação. Chamadas repetidas devolvem a mesma revisão. A interface consulta o resultado persistido e abre a prévia do clipe com a versão anterior disponível ao lado.

A consulta da montagem inclui o tipo de mídia nos intervalos da faixa e `openingStill` quando o vídeo selecionado vem imediatamente depois das imagens de abertura. `cut_opening_still` retira essas imagens da montagem e antecipa a faixa de vídeo pelo mesmo intervalo. O ponto de entrada do vídeo e as posições de voz, música e efeitos são preservados. O botão **Retirar abertura fixa** usa essa mesma operação diretamente na revisão exibida.

Os modos **Gerar continuação** e **Refazer take** usam o H3 local quando o catálogo confirma o runtime. Em **Refazer take**, a autorização fixa o vídeo selecionado, os quadros do plano e o pedido de correção. O worker executa uma nova geração, faz a verificação técnica e registra no recibo o ativo original em `replacesAssetId`. A autorização vale para uma geração. O usuário vincula o resultado ao take e faz a revisão humana em **Cinema**. Depois da aprovação, a montagem oferece **Substituir na montagem** para o clipe de origem. A operação cria uma revisão, usa a duração integral do novo take e verifica a sobreposição com os clipes vizinhos.

## Uso real esperado

Na Home, o usuário pode pedir “Crie uma cena curta de um farol acendendo”. O Codex consulta o catálogo, prepara o pedido e envia a geração autorizada à fila do ARTIFEX. O worker entrega a mídia e o recibo para vincular ao projeto.

Na aba **Continuação e edição**, o usuário pode pedir “Corte a pausa antes desta fala e deixe a trilha mais baixa”. A conversa recebe `projectId`, revisão da montagem, cena, seleção e ativos autorizados. O Codex usa as ferramentas de edição para aplicar operações no trecho e apresenta a prévia da revisão. Um pedido para continuar a história pode gerar takes adicionais no ComfyUI e incorporá-los conforme a revisão e as aprovações do projeto.

## Escopo e recuperação na Fase 06

Cada conversa pertence ao módulo e ao projeto selecionados. As ferramentas de contexto recebem o identificador do turno ativo e consultam somente o projeto autorizado. A lista de cenas e a lista de takes por cena são paginadas. A consulta de mídia retorna somente os metadados das referências selecionadas. Títulos e respostas das ferramentas são tratados como dados do projeto.

Em **Continuação e edição → Propor plano ou revisão**, o usuário escolhe o tipo, seleciona a cena ou o take e autoriza um rascunho de direção. O resultado fica pendente no projeto e pode ser reaberto pela mesma seção. Essa autorização é exclusiva para o alvo e o tipo escolhidos. Render, edição da montagem e aprovação artística têm seus próprios controles.

O SQLite guarda os identificadores, o hash do pedido, o escopo e o estado final do turno. O texto da conversa fica em memória. Após recarregar a aba, **Consultar pedido** recupera o estado, o job, a revisão ou o rascunho já registrados. Uma falha ou timeout revoga a autorização restante. O worker e os resultados persistidos seguem disponíveis quando a conversa fica indisponível. Repetir o mesmo identificador consulta o recibo em vez de reenviar o turno.

## Teste de integração

Testar pedido em linguagem natural chegando ao App Server, ferramenta MCP registrando o job e worker retornando recibo. Na montagem, verificar escopo do projeto, rejeição de revisão desatualizada e prévia da nova revisão. Ao perder a conexão do Codex, a UI sinaliza a indisponibilidade e permite reabrir o projeto. Jobs em execução continuam e podem ser consultados pela API.

## Referências

- https://developers.openai.com/blog/codex-as-a-platform
- https://developers.openai.com/plugins/concepts/mcp-server
- https://developers.openai.com/blog/openai-for-developers-2025
