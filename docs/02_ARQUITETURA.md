# 02 — Arquitetura de referência

## Stack definitiva

- **Distribuição web:** o navegador abre o ARTIFEX em HTTPS pelo domínio Pemara. O gateway autentica a sessão no Maestro e encaminha as rotas permitidas para a API no computador de produção.
- **Frontend:** React + TypeScript + Vite; UI tokens e componentes próprios; estado de servidor via query cache; validação Zod; acessibilidade WCAG 2.2 AA como meta.
- **Domínio/API local:** Python 3.11+ (compatibilidade a confirmar) e FastAPI/Pydantic v2; workers sem UI; serviços não devem crescer em único arquivo enorme.
- **Persistência:** SQLite WAL e transações, migrações versionadas; arquivos de mídia fora do banco; referências SHA-256.
- **Execução:** jobs persistentes, journal, fila, leases GPU, cancelamento cooperativo; ComfyUI só em loopback, vídeo via FFmpeg/NVENC.
- **Pedidos e edição conversacional:** Codex App Server local recebe as conversas do ARTIFEX. O Codex usa o MCP ARTIFEX para consultar contexto e executar ações tipadas pela API. A disponibilidade do Codex, o estado dos jobs e a disponibilidade dos motores têm estados próprios.
- **Runtimes:** ComfyUI instalado pode ser referenciado inicialmente como externo. Nunca alterar o runtime antigo nem mover pesos. Atualizações em runtime DEV isolado.

## C4 simplificado

```text
Usuario Windows
   └─ Navegador → HTTPS → gateway ARTIFEX → sessão Maestro
         ├─ ARTIFEX UI (React/TS: Cinema, Imago, Sonus, Forma, Projetos)
         ├─ ARTIFEX API (FastAPI loopback, auth session native, capa domínio)
         │     ├─ SQLite + Media Asset Store
         │     ├─ Project/Shot/Take Version Service
         │     ├─ Job Queue + GPU Admission
         │     ├─ Image/Video/Audio Engine Adapters
         │     └─ Timeline/FFmpeg Export Worker
         └─ Nova criação / Continuação e edição -> Codex App Server -> MCP ARTIFEX -> API autorizada

ARTIFEX Worker -> ComfyUI/Comfy API proxy (loopback) -> GPU/Modelos
ARTIFEX Worker -> FFmpeg/ffprobe/NVENC -> export
```

## Responsabilidades e limites

- A UI **não fala com ComfyUI diretamente** e nunca conhece tokens locais.
- O Codex **não grava arquivos de mídia nem decide permissões**; solicita ações tipadas ao mesmo domínio que a UI usa.
- Ajustes de montagem executados pelo domínio criam revisões recuperáveis. A conversa leva os IDs do projeto e da seleção e a revisão atual da montagem.
- Os adapters **não são donos do projeto**; recebem `GenerationRequest`, entregam `ArtifactReceipt` e erros padronizados.
- O worker **nunca interpreta prompt livre como comando de sistema**.
- `capabilities` é gerado pelo runtime detectado + configurações verificadas + status dos modelos, não por texto promocional.
- `EngineRegistry` decide elegibilidade, não faz fallback silencioso; `Auto` apresenta motivo/rota selecionada e permite usuário substituir.
- `ProjectRepository` oferece operações transacionais; I/O de assets em staging atômico.

## Contratos de integração

- API REST versionada `/v1` e SSE ou WebSocket autenticado para progresso; primeiro MVP pode usar polling.
- Efeitos com `requestId` idempotente, `jobId` opaco, estado persistente; job não pode ser marcado concluído antes da verificação de arquivo, metadados ffprobe e hash.
- `AssetRef` nunca expõe caminho absoluto no browser, apenas ID e URL de preview de mesmo host.
- `AgentBridge` mantém log de propostas, aprovações, execução e undo possível quando aplicável.
- `ComfyAdapter` usa porta configurável, `object_info`/capability discovery, envio de workflow qualificado e recibo verificável.

## Layout monorepo

```text
apps/
  web/               # React + TS, componentes/páginas
services/
  api/               # FastAPI, auth, domínios e OpenAPI
  worker/            # fila, GPU, adapters, acabamento
  mcp/               # servidor MCP ARTIFEX, validação e auditoria
packages/
  contracts/         # JSON schema / Zod / OpenAPI
  ui/                # componentes e tokens
contracts/           # schemas deste blueprint
references/          # manifest de dependências, NÃO código importado
_references/         # clone isolado e somente leitura para estudo (ignorado pelo git)
tests/               # testes integração/E2E
storage/             # dados dev não versionados
```

## Sessão local e publicação

Na sessão de desenvolvimento a UI React usa o proxy local para a API FastAPI. No domínio Pemara, o gateway serve o build React e encaminha as rotas da API pela sessão autorizada. O worker e os dados do ARTIFEX têm ciclo de vida próprio. [ARTIFEX web no domínio](17_WEB_DOMINIO.md)

## Organização recomendada do API

`api/routes/{projects,assets,jobs,engines,profiles,characters,timeline,audio,agent}.py`, `domain/{models,errors,services}`, `adapters/{comfy,ffmpeg,audio}`, `persistence/{db,migrations,repositories}`. Separar domínio de HTTP e de runtime.
