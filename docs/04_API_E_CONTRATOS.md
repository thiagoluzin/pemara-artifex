# 04 — API REST v1 e contratos tipados

## API local (primeiro MVP)

Host loopback; nunca expor por `0.0.0.0`. Comunicação do app com origem aprovada e token local de sessão (ou IPC nativo). Operações de escrita com validação de schema, rate limit e eventos auditados.

| Método | Rota | Propósito | Critério principal |
|---|---|---|---|
| GET | `/v1/health` | API está respondendo | NÃO declarar motor pronto |
| GET | `/v1/capabilities` | Capacidades verificadas da instalação | Inclui `checkedAt`, `status`, `reasons` |
| POST | `/v1/codex/turns` | Iniciar pedido em texto | Responde 202 com o estado do pedido e protege repetição pelo `requestId` |
| GET | `/v1/codex/turns/{conversationId}/{requestId}` | Ler estado e texto incremental | Exige os dois identificadores da conversa |
| POST | `/v1/codex/turns/{conversationId}/{requestId}/cancel` | Solicitar cancelamento | Só altera o pedido identificado. O resultado final vem do App Server |
| GET | `/v1/engines?mediaType=video` | Catálogo filtrado | Tipo, entrada, duração/formatos, disponibilidade |
| GET | `/v1/engines/{id}` | Capacidade detalhada | Modelo/version/workflow/limites e condicionantes |
| GET | `/v1/profiles` | Perfis de estilo, câmera, movimento, áudio | `compatibleEngineIds`, efeitos esperados e avisos |
| GET | `/v1/loras?engineId={id}` | LoRAs compatíveis | Família detectada, metadados, licença, status |
| POST | `/v1/projects` | Criar projeto | Nome + tipo + metadados; idempotência |
| GET | `/v1/projects` | Paginar projetos | Ordenação estável |
| GET | `/v1/projects/{id}` | Detalhes | Episódios/takes e resumos, sem paths brutos |
| PATCH | `/v1/projects/{id}` | Editar com controle de versão | `expectedRevision` obrigatório |
| POST | `/v1/projects/{id}/episodes` | Criar episódio | Ordenação, referência a projeto |
| PATCH | `/v1/projects/{id}/episodes/{episodeId}` | Editar, reordenar ou arquivar episódio | `expectedRevision` do projeto |
| POST | `/v1/projects/{id}/scenes` | Criar cena | Estado canônico e descrição |
| PATCH | `/v1/projects/{id}/scenes/{sceneId}` | Editar, reordenar ou arquivar cena | `expectedRevision` do projeto |
| POST | `/v1/projects/{id}/scenes/{sceneId}/takes` | Criar take planejado | Direção, ordem e vínculo com a cena |
| PATCH | `/v1/projects/{id}/takes/{takeId}` | Editar, reordenar ou arquivar take | `expectedRevision` do projeto |
| GET | `/v1/projects/{id}/history` | Ler revisões e alterações | Valores anteriores e novos |
| POST | `/v1/projects/{id}/backups` | Criar cópia local verificada | `expectedRevision`, originais e SHA-256 |
| GET | `/v1/projects/{id}/backups/{backupId}/manifest` | Baixar o manifesto da cópia | Vínculo com o projeto e a revisão |
| POST | `/v1/assets` | Registrar upload | streaming com limites, MIME real e SHA-256 |
| GET | `/v1/assets` | Listar biblioteca | Filtros de projeto e tipo, cursor |
| GET | `/v1/assets/{id}` | Metadados e proveniência | Sem diretório absoluto |
| GET | `/v1/assets/{id}/preview` | Preview autorizado | Range/Cache seguros |
| GET | `/v1/assets/{id}/thumbnail` | Miniatura para imagem ou vídeo | WebP gerado na importação |
| POST | `/v1/codex/turns` com `generation` | Autorizar uma imagem no turno Imago | Projeto, perfil e autorização única do usuário |
| GET | `/v1/generations?projectId={id}` | Listar gerações do projeto | Estados da fila e recibos |
| GET | `/v1/generations/{id}` | Estado do job | estados, progresso, ETA só se medido |
| POST | `/v1/generations/{id}/cancel` | Cancelamento cooperativo | Só job pertencente ao app/owner |
| GET | `/v1/projects/{id}/cinema` | Personagens, referências, versões e marcadores | escopo do projeto |
| POST | `/v1/projects/{id}/cinema/takes/{takeId}/versions` | Registrar versão | mídia e recibo vinculados ao projeto |
| POST | `/v1/projects/{id}/cinema/takes/{takeId}/versions/{versionId}/review` | Aprovar ou rejeitar | SHA-256 exato, motivo e histórico |
| POST | `/v1/projects/{id}/cinema/takes/{takeId}/versions/{versionId}/markers` | Marcar quadro | índice do quadro e SHA-256 |
| GET | `/v1/projects/{id}/timeline?revision=N` | Consultar montagem atual ou histórica | ordem dos clipes e mídias originais |
| POST | `/v1/projects/{id}/timeline` | Criar montagem a 24 fps | tamanho e quatro faixas persistidas |
| PATCH | `/v1/projects/{id}/timeline` | Aplicar operações de edição | `expectedRevision` e `requestId` |
| POST | `/v1/projects/{id}/timeline/restore` | Criar revisão a partir de uma anterior | histórico preservado |
| POST | `/v1/projects/{id}/timeline/exports` | Enfileirar exportação de revisão | `revision` e `contentKind` obrigatórios |
| GET | `/v1/projects/{id}/timeline/exports` | Estado de exportação e recibo | SHA-256, FPS, dimensões e duração |
| GET | `/v1/projects/{id}/timeline/exports/{exportId}/media` | Prévia ou download do MP4 | arquivo local após conclusão |
| POST | `/v1/agent/proposals` | Registrar proposta de agente | Nunca executar por default |
| POST | `/v1/agent/proposals/{id}/approve` | Aprovar por usuário | ação confirmada |

## Projetos e biblioteca na Fase 02

O OpenAPI descreve os campos e as respostas. As escritas de projeto exigem `requestId` UUID v4. Alterações no projeto ou na sua estrutura também exigem `expectedRevision`. Em conflito, a API retorna 409 e informa a revisão atual. Repetir o mesmo identificador e conteúdo recupera o recibo persistido. O campo `archived` permite arquivar e restaurar. `position` usa índice iniciado em zero dentro dos irmãos. Cenas podem ter `episodeId` nulo para cenas avulsas.

Listas de projetos e mídia usam `limit` e `cursor`. O histórico usa `beforeRevision`. O detalhe do projeto contém `project`, `episodes`, `scenes` e `takes`. A biblioteca entrega [metadados públicos do asset](../contracts/asset.schema.json), incluindo `previewUrl` e `thumbnailUrl` quando disponíveis.

O upload envia o arquivo binário no corpo de `POST /v1/assets` com `projectId`, `requestId` e `filename` na query. O `Content-Type` pode declarar o tipo ou usar `application/octet-stream`. A API verifica extensão, assinatura e leitura da mídia. O limite é 256 MiB por arquivo e 20 GiB de originais por projeto. PNG, JPEG e WebP estáticos têm limite de 40 megapixels. A prévia de vídeo aceita MP4 H.264 e a de áudio aceita WAV e MP3. A duplicação de SHA-256 no mesmo projeto retorna `ASSET_DUPLICATE`.

## Dados mínimos do `POST /v1/generations`

```json
{
  "schemaVersion": "1.0",
  "requestId": "f0a4e5df-760b-4d02-9cae-aed0711dc99a",
  "projectId": "prj_123",
  "mediaType": "video",
  "intent": "text_to_video",
  "prompt": "Cena original, dois atletas...",
  "engineSelection": {"mode": "auto"},
  "styleProfileId": "realismo_cinematografico",
  "qualityTier": "high",
  "aspectRatio": "16:9",
  "durationSeconds": 10,
  "referenceAssetIds": [],
  "loraSelections": [],
  "advanced": {}
}
```

**Observação:** exemplo de payload, não confirmação de disponibilidade de nenhum motor. O esquema completo encontra-se em `contracts/generation-request.schema.json`.

Na Fase 01, `/v1/capabilities` indica `assistant.status: available` com `reason: CODEX_SESSION_READY` quando a ponte ativada confirma a conta ChatGPT no App Server. Um código de indisponibilidade descreve falhas de configuração, instalação, conexão ou login. `generation` reporta `ADAPTERS_NOT_CONFIGURED`. `engines` lista candidatos com `status: unknown` enquanto o ARTIFEX aguarda qualificação. `engineCount` conta os candidatos listados.

## Pedidos em texto ao Codex

`POST /v1/codex/turns` recebe `conversationId` e `requestId` como UUIDs v4, `module` com `cinema`, `imago` ou `sonus`, e `prompt` de até 24 mil caracteres. `previousRequestId` é opcional. `preferences` aceita `durationSeconds` para vídeo e áudio, `format` para a proporção de vídeo ou imagem e `style` para qualquer módulo. O OpenAPI documenta os campos e a API valida o tamanho do corpo antes de interpretar o JSON.

### Sonus

- `GET /v1/sonus` informa o perfil real, as vozes disponíveis e o estado dos modos de áudio. `GET /v1/engines?mediaType=audio` consulta o motor e `GET /v1/generations?projectId={id}&mediaType=audio` filtra o histórico.
- Em `module=sonus`, `audioGeneration` autoriza uma narração com `projectId`, `profileId=sonus_narration_ptbr_v1`, `voiceId`, `text`, `rate` e `userApproval=true`. O perfil usa duração natural. A autorização vale para o texto e a voz enviados. O job retorna `receipt.audio` com amostragem, formato, voz e forma de onda.
- `GET` e `POST /v1/projects/{id}/sonus/voice-profiles` consultam e registram consentimentos para `clone` ou `convert`. O registro recebe o UUID do ativo de áudio do mesmo projeto, `ownerReference=self` e `consent=true`. `POST /v1/projects/{id}/sonus/voice-profiles/{id}/revoke` revoga a autorização e retorna o estado persistido.

O estado é `pending`, `running`, `cancelling`, `completed`, `canceled` ou `failed`. `text` contém o trecho mais recente da resposta. `error` contém um código público nas falhas. `contextReset` indica que o pedido abriu outra sessão do Codex depois que a conversa anterior ficou indisponível. O histórico corrente guarda até 12 pedidos por conversa em memória. A UI consulta o pedido original quando a conexão cai durante o envio.

Para Imago, `generation` opcional recebe `projectId`, `profileId`, `aspectRatio`, `engineSelection` e `userApproval: true`. A interface envia esses campos quando o usuário marca **Autorizar uma imagem local** e escolhe o projeto. A ponte associa o `requestId` a uma autorização de uso único no turno. O snapshot devolve `jobId` assim que a ferramenta MCP registra a fila. O cancelamento da conversa encerra a autorização. Um job já enfileirado tem cancelamento próprio.

## Máquina de estados de geração

`DRAFT → VALIDATING → QUEUED → WAITING_FOR_RESOURCES → RUNNING → VERIFYING → COMPLETED`.

Estados terminais alternativos: `FAILED`, `CANCELED`; `INTERRUPTED` exige reconciliação. Se um processo cai, não reenviar automaticamente um job incerto sem checar recibo no runtime. `PREPARED` pode existir internamente, mas não precisa ser exibido no modo simples.

Na integração do controle de Cinema, o job passa por `VERIFYING` após cada geração e associa o relatório ao hash do candidato. A nova tentativa usa o pedido original, o hash recusado e o número da tentativa como chave de deduplicação. O adaptador grava o pedido de correção antes de consultar ou enviar outro job ao runtime. Um pedido pendente usa o estado observado da fila. Uma revisão esgotada retorna `FAILED` com a causa técnica. Só `review_ready` registra o MP4 composto em `artifactIds` e avança o job para `COMPLETED`. [Regras de revisão do plano](07_CINEMA_E_CONTINUIDADE.md#controle-automático-antes-da-prévia)

## `ArtifactReceipt` obrigatório após saída

`artifactId`, `jobId`, `kind`, `sha256`, `bytes`, `mime`, `durationSeconds` se vídeo/áudio, `width`, `height`, `fps` se vídeo/imagem, `engineId`, `engineVersion`, `workflowHash`, `modelIdentifiers`, `loraVersions`, `seed`, `createdAt`, `sourceAssetIds`, `localRelativePath`, `humanReviewStatus`.

Se `ffprobe` ou abertura/decodificação falhar, o job falha; não mostrar mídia corrompida como concluída.

No primeiro fluxo, `GET /v1/generations/{id}` expõe o recibo com SHA-256, dimensões nativas, seed, hash do grafo executado, modelos, versão do ComfyUI e `humanReviewStatus: PENDING`. O arquivo PNG é conferido no Pillow e registrado na Biblioteca do projeto. O cancelamento remoto usa o identificador e a propriedade confirmada do prompt.

## Erro público padrão

```json
{
  "error": {
    "code": "ENGINE_UNAVAILABLE",
    "message": "O motor selecionado não está pronto nesta máquina.",
    "retryable": false,
    "action": "Abra Modelos para ver o que falta.",
    "details": {"missing": ["checkpoint", "node"]}
  }
}
```

Não retornar stacktrace, token, caminhos completos, hostname ou metadados internos ao navegador.

## Orientações de implementação

- Gravar schema OpenAPI gerado automaticamente na CI. IDs opacos UUID/ULID sem paths.
- Paginação e filtros estáveis; datas ISO 8601 UTC; exibição no timezone local; nomes de JSON camelCase.
- Controle concorrente `expectedRevision` para projetos, versões e timelines.
- Endpoints com ações irreversíveis exigem autorização explícita e trilha auditável.
- `Auto` decide pelo catálogo qualificado, não pelo prompt do agente; resposta de preview informa seleção justificada.
- Ao iniciar job, responder 202 + `jobId`, não esperar render síncrono no request.
