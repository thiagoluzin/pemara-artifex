# 04 — API REST v1 e contratos tipados

## Preparação do pedido e rascunhos

- Em `GET /v1/cinema/options`, cada perfil de vídeo informa `frames` e `fps`. A divisão informa a duração nominal de **um** trecho, em segundos. Na ausência de dados válidos a interface indica duração não confirmada. O recibo do trabalho continua sendo a fonte para o resultado.
- O gateway web atende `GET /draft-scope` após validar a sessão do Maestro. O JSON contém `scope`, uma cadeia hexadecimal opaca de 64 caracteres derivada por sessão para separar chaves de rascunho. Esse valor não serve para autenticação. A rota não recebe identificador do navegador.

## Mídia da galeria e quadro de partida

| Ação | Requisição JSON local | Resposta |
| --- | --- | --- |
| Copiar criação avulsa | `POST /v1/assets/{id}/copy-to-project` com `projectId` e `requestId` | 201 e Asset do destino. O original conserva ID e SHA-256. |
| Preparar âncora | `POST /v1/assets/{id}/frames` com `requestId` e `frame` inteiro a partir de zero ou `"last"` | 201 e Asset PNG no projeto do vídeo. Para `"last"`, o servidor conta os quadros decodificados e registra o índice numérico na origem. A operação não inicia geração. |

Repetir a mesma operação com o mesmo requestId recupera o recibo. Ao preparar ou copiar conteúdo idêntico, a derivação reutiliza o asset no destino e registra a origem adicional quando necessário. O upload comum mantém seu retorno de duplicidade. Um índice fora da duração retorna 422. O host autentica as duas operações e limita o corpo JSON.

## API local (primeiro MVP)

Host loopback; nunca expor por `0.0.0.0`. Comunicação do app com origem aprovada e token local de sessão (ou IPC nativo). Operações de escrita com validação de schema, rate limit e eventos auditados.

| Método | Rota | Propósito | Critério principal |
|---|---|---|---|
| GET | `/v1/health` | API está respondendo | NÃO declarar motor pronto |
| GET | `/v1/capabilities` | Capacidades verificadas da instalação | Inclui `checkedAt`, `status`, `reasons` |
| POST | `/v1/codex/turns` | Iniciar pedido em texto | Responde 202 com o estado do pedido e protege repetição pelo `requestId` |
| GET | `/v1/codex/turns/{conversationId}/{requestId}` | Ler estado, texto incremental e resultado registrado | Exige os dois identificadores da conversa |
| POST | `/v1/codex/turns/{conversationId}/{requestId}/cancel` | Solicitar cancelamento | Só altera o pedido identificado. O resultado final vem do App Server |
| GET | `/v1/codex/projects/{projectId}/drafts` | Reabrir os 20 rascunhos mais recentes de Cinema | Exige sessão local autorizada e projeto existente |
| GET | `/v1/engines?mediaType=video` | Catálogo filtrado | Tipo, entrada, duração/formatos, disponibilidade |
| GET | `/v1/engines/{id}` | Capacidade detalhada | Modelo/version/workflow/limites e condicionantes |
| GET | `/v1/profiles` | Perfis de estilo, câmera, movimento, áudio | `compatibleEngineIds`, efeitos esperados e avisos |
| GET | `/v1/music` | Opções do Musica | `engines` informa disponibilidade e durações, `genres` lista os perfis e `collectionId` identifica a Galeria avulsa usada em `audioGeneration.projectId` |
| GET | `/v1/loras?engineId={id}` | LoRAs compatíveis | Família detectada, metadados, licença, status |
| POST | `/v1/projects` | Criar projeto | Nome + tipo + metadados; idempotência |
| GET | `/v1/projects` | Paginar projetos | Ordenação estável |
| GET | `/v1/projects/{id}` | Detalhes | Episódios/takes e resumos, sem paths brutos |
| PATCH | `/v1/projects/{id}` | Editar, arquivar no G: ou restaurar | `expectedRevision` obrigatório |
| POST | `/v1/projects/{id}/delete` | Apagar o projeto e os dados que pertencem a ele | `expectedRevision` e `confirmName` correspondem ao projeto atual |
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

O OpenAPI descreve os campos e as respostas. As escritas de projeto exigem `requestId` UUID v4. Alterações no projeto ou na sua estrutura também exigem `expectedRevision`. Em conflito, a API retorna 409 e informa a revisão atual. Repetir o mesmo identificador e conteúdo recupera o recibo persistido. `position` usa índice iniciado em zero dentro dos irmãos. Cenas podem ter `episodeId` nulo para cenas avulsas.

Em `PATCH /v1/projects/{id}/scenes/{sceneId}`, `cameraPlan` salva a abertura e o encerramento do plano em uma revisão da cena. Cada posição define o ângulo horizontal, a elevação, a distância, a lente e a altura do ponto de mira. O detalhe do projeto devolve o plano junto da cena, com valor nulo em cenas sem plano. Os ZIPs anteriores continuam restauráveis. [Contrato de câmera](../contracts/camera-plan.schema.json)

Em `PATCH /v1/projects/{id}`, `archived: true` grava e verifica o pacote do projeto antes de remover os arquivos ativos. `archived: false` valida o pacote e restaura os arquivos. `archivedOnDisk` sinaliza que o projeto está no G:. `storageOperation` indica uma operação iniciada que ainda pode ser concluída. A exclusão exige o nome exato e retorna `{ "projectId": "…", "deleted": true }`. Gerações e exportações em andamento bloqueiam as operações de armazenamento com `PROJECT_WORK_ACTIVE`.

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

`POST /v1/codex/turns` recebe `conversationId` e `requestId` como UUIDs v4, `module` com `cinema`, `imago`, `sonus` ou `music`, e `prompt` de até 24 mil caracteres. `previousRequestId` é opcional. `preferences` aceita `durationSeconds` para vídeo e áudio, `format` para a proporção de vídeo ou imagem e `style` para qualquer módulo. O OpenAPI documenta os campos e a API valida o tamanho do corpo antes de interpretar o JSON.

### Sonus

- `GET /v1/sonus` informa a disponibilidade dos motores, os perfis de interpretação e o estado da separação de fundo. `GET /v1/engines?mediaType=audio` consulta os motores e `GET /v1/generations?projectId={id}&mediaType=audio` filtra o histórico do projeto.
- Para texto para voz em `module=sonus`, `audioGeneration` recebe `projectId`, `profileId=sonus_drama3_ptbr_v1`, `presetId`, `text`, `title` e `userApproval=true`. O campo opcional `voiceProfileId` seleciona uma referência de clonagem autorizada. O recibo registra a interpretação, as amostras e a forma de onda.
- Para troca de voz, `audioGeneration` recebe `projectId`, `profileId=sonus_seed_vc_v1`, `sourceAssetId`, `audioTrack`, `voiceProfileId`, `preserveBackground`, `title` e `userApproval=true`. `GET /v1/projects/{id}/sonus/conversion-source/{assetId}` informa as faixas presentes, a duração e a origem temporal do ativo.
- `GET` e `POST /v1/projects/{id}/sonus/voice-profiles` consultam e registram consentimentos para `clone` ou `convert`. O registro recebe `requestId`, `sourceAssetId` do mesmo projeto, `ownerReference=self` e `consent=true`. Para `clone`, informe `label` e `transcript`. `allowConversion=true` amplia o consentimento à troca de voz quando a gravação tem até 30 segundos. `POST /v1/projects/{id}/sonus/voice-profiles/{id}/revoke` revoga a autorização e retorna o estado persistido.

O estado é `pending`, `running`, `cancelling`, `completed`, `canceled` ou `failed`. `text` contém o trecho mais recente da resposta em memória. `error` contém um código público. `contextReset` indica uma nova sessão do Codex ou a recuperação de um recibo após sair da memória. A resposta vincula `jobId`, `timelineResult` ou `draftResult` quando a ação já foi registrada. A consulta após reinício retorna o recibo com `text` vazio. Um turno interrompido antes do estado final retorna `CODEX_TURN_INTERRUPTED`.

Um turno Cinema com `draftProposal` fixa `projectId`, `userApproval: true` e um único alvo. Use `sceneId` para um novo plano ou `takeId` para a revisão de um take. O resultado tem `proposalId`, `projectId`, `action`, `status: PENDING`, `createdAt`, `title`, `direction` e o identificador selecionado. O mesmo turno aceita uma única proposta. Projetos, aprovações e resultados são vinculados no host.

Para Imago, `generation` fixa destino, perfil, motor, modo e referências autorizadas. A criação avulsa usa o ID interno da galeria. A ponte vincula o requestId ao turno e devolve o jobId quando a fila o recebe.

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

## Imago — edição por máscara

Na sessão local, GET /v1/assets/{sourceId}/masks lista as seleções daquela imagem. POST no mesmo endereço recebe um PNG com transparência e requestId na query. As dimensões correspondem ao original após a orientação EXIF. O alfa zero protege o pixel e a opacidade parcial controla a mistura nas bordas. Cada seleção distinta recebe um ativo imutável no destino da fonte. Repetir o salvamento dos mesmos pixels recupera o ativo existente.

O pedido autenticado do Codex em imageMode=mask vincula uma referência e maskAssetId. O worker envia ao motor de referência uma janela ao redor da seleção, com contexto e proporção ajustados ao perfil. Na volta desfaz o ajuste, aplica o alfa da máscara e registra o PNG nas dimensões da fonte. O recibo maskedEdit identifica a referência, a máscara, as dimensões finais e as contagens de pixels alterados dentro e fora dela. A saída reutilizável é de oito bits por canal. A versão salva e o original podem ser comparados na geração. Reabrir máscara recupera a seleção exata daquele recibo.

## Imago — expansão de bordas

O painel consulta `imageEngines[].supportsExpansion` em `GET /v1/capabilities`. O pedido ao Codex usa `imageMode=expand`, `intent=image_edit`, uma imagem de referência no projeto e o objeto `expansion` com `left`, `top`, `right` e `bottom` em pixels. Cada margem admite um inteiro de 0 a 2.048. Pelo menos uma margem precisa ser positiva e a saída pode ter até 40 megapixels. A API verifica o perfil Qwen e os nós locais necessários.

O ativo de saída é um PNG nas dimensões da fonte orientada somadas às margens. A região original conserva os valores de cor e alfa de oito bits. O recibo `expansion` contém a referência, as quatro margens, as dimensões originais e a área acrescentada em pixels. A galeria permite abrir a fonte ou usar a versão ampliada como nova referência.

## Cinema — zoom central guiado

`GET /v1/cinema/options` informa disponibilidade e motivos em `engines[].cameraProfiles.center_zoom_125` no H3 Base. A autorização de vídeo admite `cameraProfile: "center_zoom_125"` com `profileId: "h3_base_native_v1"`, `clipMode: "first"` e uma referência do próprio destino. O worker consulta o runtime novamente ao despachar o job. O campo opcional fica fora da impressão digital de pedidos que usam o modo anterior. O recibo inclui `camera.targetScale` e `camera.lastFrameCrop` nas coordenadas da abertura já ajustada à saída. A escala registrada no recibo é a solicitada ao modelo.

No modo `reference`, `engines[].modes.reference.referenceCounts` informa as quantidades aceitas naquele perfil. O ARTIFEX verifica o tipo, o prefixo e os limites das entradas dinâmicas do ComfyUI e aplica o máximo do produto. No perfil Coreografia, a referência do nó principal e as quatro guias da timeline são verificadas no mesmo grafo. A seleção do motor e o despacho do worker usam esse contrato. Quando o runtime confirma o modo, mas a contagem da solicitação ultrapassa suas entradas, a seleção retorna `409 VIDEO_REFERENCE_COUNT_UNAVAILABLE`.

## Intercâmbio de montagem, elenco e câmera

- `GET /v1/projects/{projectId}/timeline/interchange?revision=N` baixa um OTIOZ com a revisão solicitada, faixas em ordem, lacunas, intervalos de origem com fim exclusivo e uma cópia de cada mídia utilizada. O exportador verifica o SHA-256 ao empacotar. O volume por clipe fica nos metadados ARTIFEX. O MP4 de exibição continua disponível pelo exportador FFmpeg.
- A criação e a atualização de personagem aceitam `sceneLook` com `sceneId`, `wardrobe` e de uma a três `referenceAssetIds` do projeto. Uma atualização com `expectedRevision` preserva os figurinos das outras cenas. `GET /v1/projects/{projectId}/cinema/scenes/{sceneId}/characters/{characterId}` devolve a ficha para abrir o Cinema com as imagens na ordem salva.
- `GET /v1/loras?profileId=…&clipMode=…` qualifica os arquivos para o modo solicitado. Uma vinculação Pika Flex exige o SHA-256 da versão qualificada. O catálogo de câmera envia a direção textual ao motor. A disponibilidade do zoom guiado vem de `/v1/cinema/options`.

## Inventário de licenças

`GET /v1/engines` devolve `licenseInventory` junto a `items`. O inventário versionado relaciona motores, artefatos e textos dos titulares. `GET /v1/loras`, com ou sem o filtro de perfil e modo, devolve `licenseEvidence.status`. A evidência de um arquivo só é associada quando o SHA-256 atual coincide com o registro. `unverified` indica documentação a confirmar, inclusive quando a fonte do arquivo foi encontrada e o publicador não declarou termos para ele.

## Projeto portátil e sessão web

- `GET /v1/projects/{projectId}/package` baixa um ZIP com o catálogo, as revisões e os arquivos do projeto. `POST /v1/projects/package/restore` recebe `application/zip` e retorna `201` com `projectId` e `assetCount`. A API prepara a cópia em armazenamento temporário antes de publicar o projeto, verifica SHA-256, vínculos do catálogo e assinatura das mídias. Um projeto já existente retorna `409`.
- A API admite até 32 GiB por ZIP e até 120 segundos para recebê-lo. O transporte web pode encerrar a requisição antes do limite da API. Um tamanho declarado inválido retorna `422`, um ZIP grande demais retorna `413`, o tempo de recebimento excedido retorna `408` e espaço insuficiente retorna `507`.
- No domínio web, a API retorna `401` com `error.code` igual a `MAESTRO_LOGIN_REQUIRED` para uma sessão ausente ou vencida. `GET /v1/health` passa pela mesma autenticação do gateway e serve para conferir se o acesso foi renovado.

## Sugestão e prévia de corte local

Na sessão autenticada, use `POST /v1/projects/{project_id}/timeline/cut-suggestion` com `requestId`, `expectedRevision`, `leftClipId` e `rightClipId`. A API resolve os arquivos pelos clipes do projeto e confere seus SHA-256. Os vídeos devem estar contíguos na mesma faixa, em ordem A → B. A resposta é `{"status":"no_match"}` ou `status=suggested` com `leftOutFrame` (exclusivo), `rightInFrame` (inclusivo), `direction` e `coveragePercent`. Os quadros são relativos à origem na grade da montagem.

`POST /v1/projects/{project_id}/timeline/cut-preview` recebe os mesmos campos e os dois quadros de corte. Retorna um MP4 temporário com até dois segundos. As duas rotas compartilham os limites de concorrência da análise local. Revisão divergente retorna 409, par ou intervalo inválido retorna 422 e capacidade ocupada retorna 429. Nenhuma das rotas grava uma revisão. A aplicação usa um único `PATCH /timeline` com duas operações `trim`, uma `move` e a mesma revisão esperada.

## Montagem do filme

As rotas abaixo usam o prefixo autenticado `/v1/projects/{project_id}/film`. Cada mutação recebe um `requestId` UUIDv4.

| Método e sufixo | Operação |
| --- | --- |
| `GET` na raiz | Revisão atual, sequências em ordem e exportações recentes com estado, tentativa, progresso e recibo |
| `PATCH` na raiz | Salva nova revisão com `expectedRevision` (zero no início) e lista ordenada `sequences`. Cada entrada contém `id`, `name` e `revision` do editor. Conflitos de revisão retornam 409. |
| `POST /exports` | Fixa `revision` do filme e `contentKind` e enfileira o render. O identificador da exportação é o do pedido. |
| `POST /exports/{id}/pause` e `/resume` | Interrompe com checkpoints ou retoma o mesmo pedido. O progresso vem do worker. |
| `GET /exports/{id}/media` | Serve o MP4 concluído ao projeto dono. `?download=true` solicita download. |

O worker de timeline processa as duas filas sob o mesmo lock. O checkpoint inclui a geometria e as faixas da revisão, os hashes das fontes, o codificador e a versão do método de render. O recibo final identifica sequência, revisão, quadros, quantidade de clipes, hash da parte e reaproveitamento na última tentativa. O ZIP anterior à migração 0011 restaura com a lista de filmes vazia.
