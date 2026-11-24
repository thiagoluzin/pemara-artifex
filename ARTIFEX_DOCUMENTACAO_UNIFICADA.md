# PEMARA ARTIFEX — DOCUMENTAÇÃO UNIFICADA
Versão: 24/11/2026. Este arquivo agrega as instruções técnicas; scripts, schemas e imagem permanecem em arquivos separados no ZIP.


---

## ARQUIVO: `README.md`

# PEMARA ARTIFEX — Kit de especificação para Inkling 2 Mini

**Data-base:** 24/11/2026 · **status:** projeto NOVO, independente do Maestro · **idioma:** pt-BR.

Este pacote é um **blueprint de engenharia**, com documentação, contratos e prompts graduais para o **Inkling 2 (preferencialmente Inkling 2 Mini local)** começar a desenvolver o produto. **Não é um programa pronto** e nenhum motor foi instalado, atualizado ou executado por este pacote.

## Missão

Criar o **PEMARA ARTIFEX**, um desktop Windows premium e local-first com três portas de entrada: **Cinema (vídeo), Imago (foto) e Sonus (áudio)**, mais **Forma (biblioteca de personagens/cenários/LoRAs)**, **Projetos (roteiro → episódio → cena → take → versão → montagem)** e **Codex (copiloto com MCP)**. Uso simples por botões; ajustes técnicos ficam em “Avançado”. A geração roda nos motores locais compatíveis via ComfyUI/worker; o app nunca promete recursos que o modelo não suporta.

## Como usar — muito importante

1. Descompacte em uma pasta nova, de preferência `E:\Pemara\artifex` (caminho configurável). **Não descompacte sobre `E:\Pemara\maestro`**.
2. Abra `00_COMECE_AQUI_INKLING_2.md`.
3. Dê ao Inkling 2 Mini o arquivo `PROMPT_MESTRE_INKLING_2.txt` e acesso somente à pasta de trabalho do ARTIFEX; leia `AGENTS.md`.
4. O Inkling deve fazer **apenas Fase 00** antes da Fase 01. Cada fase tem um prompt em `prompts/` e critérios de aceite em `docs/12_TESTES_ACEITE.md`.
5. `scripts/baixar_referencias.ps1` baixa os repositórios de estudo **em diretório separado**, nos commits fixados. NÃO instala dependências dos projetos nem baixa pesos.
6. A documentação é a fonte da verdade; quando houver dúvida, o Inkling escreve uma decisão em `docs/decisoes/` e segue com uma escolha reversível.

## Leitura por prioridade

- `00_COMECE_AQUI_INKLING_2.md`: como começar, restrições e primeira entrega.
- `PROMPT_MESTRE_INKLING_2.txt`: texto pronto para colar na IA local.
- `AGENTS.md`: regras permanentes para Inkling e para revisão futura com Codex.
- `docs/01_PRODUTO_E_ESCOPO.md`: objetivos, MVP e fora de escopo.
- `docs/02_ARQUITETURA.md` e `docs/04_API_E_CONTRATOS.md`: interfaces e limites.
- `docs/03_UX_E_DESIGN_SYSTEM.md`: identidade visual e telas.
- `docs/05_DADOS_E_PROJETOS.md`: entidades, continuidade e versões.
- `docs/06_MOTORES_PERFIS_LORAS.md`: capacidade real por modelo.
- `docs/07_CINEMA_E_CONTINUIDADE.md`, `docs/08_SONUS_AUDIO.md`, `docs/09_CODEX_MCP.md`.
- `docs/10_OPEN_SOURCE_REFERENCIAS.md`: IV Studio, OpenField, InvokeAI e ferramentas.
- `docs/11_SEGURANCA_LICENCAS.md`, `docs/12_TESTES_ACEITE.md`, `docs/13_ROADMAP_E_TAREFAS.md`, `docs/14_GPU_E_OPERACAO.md`, `docs/15_MIGRACAO_MAESTRO.md`, `docs/16_COMPONENTES_E_ESTADOS_UI.md`.
- `contracts/`: schemas JSON para orientar a API e testes.
- `design/previa_referencia.png`: **referência aprovada** de densidade visual; corrigir conteúdo fictício e não replicar logotipos sem revisão.

## Arquitetura-alvo

`Tauri 2/Rust (shell Windows) → React/TypeScript (UI) → API local Python/FastAPI (domínio) → fila/jobs → adapters → ComfyUI/FFmpeg/áudio`, com **MCP ARTIFEX** acessado pelo Codex App Server. O Codex é **opcional**, jamais um gargalo para apertar “Gerar”.

## Definição de pronto MVP

Com modelos simulados de forma explicitamente identificada ou reais (conforme disponibilidade): criar projeto, salvar personagens/referências, exibir motores/LoRAs elegíveis, preencher pedido de foto/vídeo/áudio, enfileirar, acompanhar status, reabrir biblioteca, versionar take, montar uma timeline de vídeo+áudio e exportar um MP4 de **mídias reais de entrada** com FFmpeg. **Sem gerar arquivos falsos marcados como resultados reais.**

## Notas importantes

- A renderização GPU só será habilitada após `preflight`, modelo compatível, autorização e testes de integração. O H3 existente do Maestro NÃO será modificado.
- A arte aprovada mostra azul-marinho `#12355B`, laranja neon `#FF6A00`, branco `#FFFFFF`; interface enxuta com sidebar, três módulos, projetos recentes e painel de criação contextual.
- Inkling 2 Mini e H3 podem disputar a mesma VRAM. Não iniciar inferência simultânea sem teste de capacidade; não matar processos por PID genérico.
- Fontes da comunidade têm licenças e dependências próprias; consulte o inventário em `references/open_source_lock.json`.




---

## ARQUIVO: `00_COMECE_AQUI_INKLING_2.md`

# INÍCIO OBRIGATÓRIO — INKLING 2 MINI

Você é o **implementador local inicial** de um aplicativo NOVO: PEMARA ARTIFEX. O Codex será o segundo revisor/refinador, não a fonte de verdade da primeira versão.

## Antes de escrever código

1. Leia `AGENTS.md`, `docs/01_PRODUTO_E_ESCOPO.md`, `docs/02_ARQUITETURA.md`, `docs/03_UX_E_DESIGN_SYSTEM.md` e `docs/13_ROADMAP_E_TAREFAS.md`.
2. Verifique a pasta atual e o Git. Recuse trabalhar dentro de `maestro/`, `pemara_harness/` ou runtime ComfyUI da produção.
3. Faça um inventário local **somente leitura**: Python, Node, Rust, FFmpeg, GPU, portas e disponibilidade do ComfyUI, salvando em `evidence/preflight.md`. Se não houver alguma ferramenta, siga com frontend/API em modo de desenvolvimento sem inventar instalação.
4. Crie a estrutura modular proposta na Fase 00. Não implemente todo o produto de uma vez. **Faça uma etapa, execute os testes, salve um checkpoint/commit e apresente resumo.**

## Primeira entrega (Fase 00)

- Monorepo novo com `apps/desktop`, `apps/web`, `services/api`, `services/worker`, `services/mcp`, `packages/contracts`, `packages/ui`, `tests/`, `evidence/`.
- Projeto Vite + React + TypeScript, com tokens da marca e tela HOME alinhada à `design/previa_referencia.png` (sem preencher a tela inteira com controles).
- API FastAPI mínima, `GET /v1/health`, `GET /v1/capabilities`, testes unitários e CORS local restrito.
- CLI ou scripts de start/stop dev que não tocam Maestro. Sidecar Tauri só depois de frontend/API funcionais.
- Dados de interface demonstrativos **claramente nomeados DEMO**. Nada de status fictício "modelo online".
- README de instalação local, logs sem segredo, comando de teste e `evidence/fase_00.md` com o que passou/falhou.

## Trabalho em sessões curtas

Depois da Fase 00, use `prompts/FASE_01_HOME.md`, depois `FASE_02_DADOS_API.md` etc. Se o contexto ficar grande, peça/abra somente documentos da fase. Escreva sempre `evidence/progresso.md` com arquivos alterados, testes, pendências e próximo passo.

## Regras de bloqueio

- Sem downloads de pesos, setup de runtimes, atualizações do ComfyUI ou instalação de projetos de referência sem solicitação explícita.
- Sem usar modelos pagos, credenciais reais, cloud, túneis ou tokens em frontend.
- Sem excluir/renomear arquivos de produção. Sem tocar no histórico real do Maestro.
- Sem colocar ferramentas MCP que aceitem shell arbitrário, paths arbitrários ou upload sem limites.
- Sem prometer clones de voz, cenas e extensões de vídeo quando motor não estiver pronto.




---

## ARQUIVO: `AGENTS.md`

# Instruções permanentes para agentes locais (Inkling 2) e Codex

1. **Identidade e escopo:** ARTIFEX = produto NOVO. Não criar “Maestro 5.0”. Só reusar componentes legados via adapters auditados, em runtime isolado.
2. **Usuário primeiro:** modo Simples sempre padrão, controle Avançado recolhido; o botão deve fazer algo real ou estar claramente desativado.
3. **Fonte da verdade:** `docs/`, `contracts/`, `references/open_source_lock.json`; contratos e evidências antes de integrar código de terceiros.
4. **Pilares:** Cinema, Imago, Sonus, Forma, Projetos, Codex; backend separa Media, Project, Generation, ModelCapability, Asset, Timeline, Voice, Agent.
5. **Autoridade:** usuário aprova despesas, downloads, publicação, exclusão, clonagem de voz, alterações destrutivas e render de alta VRAM; Codex só propõe/solicita por API autorizada.
6. **Arquitetura:** shell Tauri/Rust apenas nativo; UI React/TS; API FastAPI; worker independente; modelo/ComfyUI separado; MCP não implementa operações privilegiadas sozinho.
7. **Não mentir:** status da geração vem de jobs; readiness vem do runtime; não usar tempos/resoluções de exemplo como capacidade real.
8. **Recursos:** filas duráveis, idempotência, locks, cancelamento e recuperação; sem force kill de trabalhos sem ownership comprovada.
9. **Referências:** código MIT/Apache pode ser adaptado com atribuição; GPL só via integração por processo/serviço revisada ou estudo. Preserve copyright, notice e licença. Nunca integrar binários de origem desconhecida.
10. **Segurança:** loopback, token/capabilities, restrição de paths, limites de upload, validação MIME por assinatura, SSRF/CSRF/XSS e logs redigidos; defesa em profundidade. Principais mudanças requerem testes.
11. **UX:** `#12355B`, `#FF6A00`, `#FFFFFF` e secundárias definidas; sem gradientes excessivos e sem muito brilho.
12. **Preservar dados:** sem edição direta em bancos legados; importação copy-only com checksums; nunca confiar em paths enviados pelo browser.
13. **Boas práticas:** mudanças pequenas, modularidade, testes claros, registro em `evidence/`, sem commits gigantes; especifique a fase no commit.
14. **Ao concluir cada fase:** resumo do que mudou, evidência de comandos executados, pendências e riscos; não mascarar falhas.
15. **Não planejar no lugar de executar:** depois de ler a fase, implemente o escopo solicitado, não permaneça só descrevendo intenção.

## Definition of done por arquivo

- Typecheck/lint/format adequados; testes de API e UX; mensagens de erro úteis; contratos atualizados; sem segredo; nenhum caminho hardcoded com dados pessoais; suporte Windows; reversão sem perda.

## Quando chegar a vez do Codex

Codex recebe o projeto, `docs/`, `contracts/` e `evidence/`. Audita diff, valida arquitetura, segurança e testes; corrige de forma incremental. Não reescrever o MVP nem substituir biblioteca por capricho. O protocolo correto é **Codex App Server** + MCP do ARTIFEX; não depender de um servidor Codex-MCP removido de versões atuais.




---

## ARQUIVO: `docs/01_PRODUTO_E_ESCOPO.md`

# 01 — Visão de produto, UX e escopo

## Proposta

PEMARA ARTIFEX é uma plataforma de produção criativa local-first para pessoas que **não precisam aprender IA técnica**. O cliente escolhe “vídeo”, “foto” ou “áudio”; escolhe estilo, qualidade, formato, duração e motor (Auto ou explícito); insere prompt e referências; gera e salva dentro de um projeto. Qualquer resultado pode se tornar referência, take, personagem, elemento de timeline ou versão derivada.

## Público

- Iniciante: nenhum conceito de checkpoint/steps/CFG/node é necessário.
- Criador intermediário: presets cinematográficos e estilos, referências, perfis e retakes.
- Avançado: motor específico, LoRAs compatíveis, força, seed, steps, VAE/workflow qualificados, relatórios e export.

## Navegação principal

- **Início:** três caminhos Cinema, Imago, Sonus; últimos projetos; painel Nova criação contextual.
- **Projetos:** busca, abrir, duplicar, arquivar; dentro: episódios, cenas, takes, personagens, mídia, montagem.
- **Biblioteca:** imagens, vídeos, músicas, áudios, referências, versões, filtros, tags, proveniência.
- **Modelos:** instalado/compatível/offline, família, capacidades e espaço; instalação só com permissão.
- **Perfis:** estilo visual, cinematografia, movimento, identidade, acabamento, LoRAs.
- **Recursos:** filas, GPU, histórico técnico, suporte e diagnóstico; sem métricas invadindo a Home.
- **Codex:** painel/chat opcional lateral ou por atalho, com contexto do projeto/take.

## Funcionalidades do MVP 1 (obrigatórias)

1. Criar/abrir/renomear projeto e preservar estado no disco.
2. Nova criação por três caminhos com parâmetros claros e validação por capacidades.
3. Biblioteca de assets e referências com thumbnails, hash, versões, tags e origem.
4. Um adaptador ComfyUI (sem modificar runtime) para geração de imagem e/ou vídeo quando qualificado; simulação só em fixture de teste, explicitamente marcada.
5. Som: pelo menos um adaptador de transcrição/voz ou efeito local após qualificação; placeholder sem ação falsa antes disso.
6. Visualizador, comparação lado a lado, aprovar/rejeitar, enviar mídia à timeline.
7. Timeline com vídeo/voz/música/SFX e exportação confiável via FFmpeg, começando simples.
8. MCP mínimo com ferramentas seguras list/read, e criação de propostas; Codex opcional.
9. Catálogo de perfis e LoRAs com compatibilidade baseada em dados, não em heurística apenas nominal.
10. Modo Simples/Avançado e estados honestos (indisponível, instalável, bloqueado, pronto).

## Depois do MVP (não bloquear a primeira versão)

- Camera stage 3D, motion transfer sofisticado, reconstrução 3D, retake por máscara temporal, treinamentos de LoRA, cloud, múltiplos usuários, colaboração em rede, HDR, masterização complexa, escalonamento multi-GPU.
- Primeiro inserir contratos/interfaces para estas possibilidades, não seus implementations.

## Fora de escopo expresso na Fase 00

- Render real, instalação de pesos, migração de banco Maestro, auto-edição do Codex, publicação web pública, billing e assinatura, troca de senha do Maestro, controle de processos desconhecidos.

## Objetivos de aceitação

- Usuário inicia nova criação em até três decisões principais após escolher módulo.
- Abre um projeto e encontra os mesmos takes e configurações ao reiniciar.
- Tarefas com falha mostram erro/como corrigir; não retornam "sucesso" com vídeo inexistente.
- Alterações não destrutivas mantêm original.
- Qualidade e durações são apenas ofertas quando suportadas por engine e orçamento da GPU.




---

## ARQUIVO: `docs/02_ARQUITETURA.md`

# 02 — Arquitetura de referência

## Stack definitiva

- **Windows desktop:** Tauri 2 + Rust (shell, bandeja, file dialogs, permissões, serviço local, logs de aplicação, empacotamento). A UI React roda em WebView2.
- **Frontend:** React + TypeScript + Vite; UI tokens e componentes próprios; estado de servidor via query cache; validação Zod; acessibilidade WCAG 2.2 AA como meta.
- **Domínio/API local:** Python 3.11+ (compatibilidade a confirmar) e FastAPI/Pydantic v2; workers sem UI; serviços não devem crescer em único arquivo enorme.
- **Persistência:** SQLite WAL e transações, migrações versionadas; arquivos de mídia fora do banco; referências SHA-256.
- **Execução:** jobs persistentes, journal, fila, leases GPU, cancelamento cooperativo; ComfyUI só em loopback, vídeo via FFmpeg/NVENC.
- **Chat/IA assistente:** serviço MCP ARTIFEX (recursos e ferramentas validados) + Codex App Server local, login separado e controles de aprovação. O produto funciona sem Codex.
- **Runtimes:** ComfyUI instalado pode ser referenciado inicialmente como externo. Nunca alterar o runtime antigo nem mover pesos. Atualizações em runtime DEV isolado.

## C4 simplificado

```text
Usuario Windows
   └─ ARTIFEX Desktop (Tauri/Rust)
         ├─ ARTIFEX UI (React/TS: Cinema, Imago, Sonus, Forma, Projetos)
         ├─ ARTIFEX API (FastAPI loopback, auth session native, capa domínio)
         │     ├─ SQLite + Media Asset Store
         │     ├─ Project/Shot/Take Version Service
         │     ├─ Job Queue + GPU Admission
         │     ├─ Image/Video/Audio Engine Adapters
         │     └─ Timeline/FFmpeg Export Worker
         └─ Assistant Bridge (Codex App Server) <---> MCP ARTIFEX --> API autorizada

ARTIFEX Worker -> ComfyUI/Comfy API proxy (loopback) -> GPU/Modelos
ARTIFEX Worker -> FFmpeg/ffprobe/NVENC -> export
```

## Responsabilidades e limites

- A UI **não fala com ComfyUI diretamente** e nunca conhece tokens locais.
- O Codex **não grava arquivos de mídia nem decide permissões**; solicita ações tipadas ao mesmo domínio que a UI usa.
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
  desktop/           # Tauri/Rust, launcher e IPC autorizados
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

## Iniciar sem Rust?

Na Fase 00, construa frontend web local e API; após ficarem estáveis, encapsule com Tauri. Isso reduz atrito do Inkling e não muda o compromisso de um aplicativo desktop final.

## Organização recomendada do API

`api/routes/{projects,assets,jobs,engines,profiles,characters,timeline,audio,agent}.py`, `domain/{models,errors,services}`, `adapters/{comfy,ffmpeg,audio}`, `persistence/{db,migrations,repositories}`. Separar domínio de HTTP e de runtime.




---

## ARQUIVO: `docs/03_UX_E_DESIGN_SYSTEM.md`

# 03 — UX, identidade visual e telas

## Direção de arte aprovada

**Azul-marinho, laranja neon e branco**. A segunda prévia foi aprovada como direção mais limpa. A referência é `design/previa_referencia.png`: barra superior estreita, sidebar curta, hero amplo mas não gigantesco, três cartões (Cinema, Imago, Sonus), três projetos recentes e painel contextual Nova criação à direita. Não incluir faixa de paleta, cinco banners ou estatísticas falsas na Home.

### Tokens normativos

| Papel | Hex | Uso |
|---|---|---|
| navy-primary | `#12355B` | fundo/base azul-marinho visível |
| navy-depth | `#0F2742` | profundidade dos painéis |
| navy-surface | `#173D68` | cards e áreas elevadas (ajustar contraste) |
| navy-hover | `#1A4A7A` | hover, foco suave |
| orange-neon | `#FF6A00` | CTA, seleção, foco visível e destaques |
| orange-hover | `#FF8533` | hover de botões (com texto contrastante) |
| white | `#FFFFFF` | texto principal e fundos de ícones |
| text-muted | `#C9D6E3` | texto secundário |
| border | `#34618B` | separadores discretos |

Use `design/tokens.css` como origem dos CSS custom properties. A cor azul deve ser claramente azul, nem #0B1426 quase preto, nem #174778 claro demais. O laranja é ação, NÃO decorar todas as bordas ou ícones.

## Home (desktop 1440+)

- Barra superior com ARTIFEX à esquerda, campo buscar e menus de ajuda/perfil à direita.
- Sidebar de ~220–250 px com Início, Projetos, Biblioteca, Modelos, Perfis, Recursos. Sem números, sem 15 itens.
- Área hero discreta com mensagem curta. Evitar textão e imagem com marca de personagem de terceiros; usar mídia licenciada/original.
- Trio de cartões Cinema, Imago, Sonus com imagem representativa opcional e CTA acessível.
- Abaixo: Projetos recentes (miniaturas clicáveis, nome, categoria, data, número real de cenas). Estado vazio com ação “Criar projeto”.
- Painel Nova criação à direita em desktop; contexto muda conforme seleção de Cinema/Imago/Sonus; campos básicos visíveis, avançados sob acordeão.
- Status GPU/fila discreto em Recursos; não abrir painel de métricas ao iniciar.

## Caminho iniciante: vídeo

**Vídeo → Prompt → Estilo (Realismo/Anime/CGI/Videogame/Cartoon/Quadrinhos) → Duração → Formato → Qualidade → Motor Auto ou específico → Referências opcionais → Gerar.**

Campos: `styleProfileId`, `durationSeconds`, `aspectRatio`, `qualityTier`, `engineId`, `referenceAssetIds`, `projectId`. Mostrar duração máxima por take, diferença entre duração total da sequência e capacidade nativa; 30/60 s pode exigir múltiplos takes. Não oferecer opção impossível sem explicação.

## Caminho iniciante: foto

**Foto → Prompt → Formato → Qualidade → Estilo → Motor → Gerar**. Na área de resultado: variar, usar como personagem/cenário, editar com máscara, ampliar, salvar no projeto, comparar original.

## Caminho iniciante: áudio

**Áudio → Música / Narração / Converter voz / Clonar voz / SFX / Sonorizar vídeo → campos relevantes → Gerar**. Presets de idioma, instrumental/vocal, letra, duração, emoção. Solicitar consentimento afirmativo para amostra de voz real de terceiro.

## Tela projeto

- Header: nome, tipo, formato, status, botão Nova cena/take.
- Abas: Visão, Episódios/Cenas, Personagens e locais, Biblioteca, Montagem, Histórico.
- Scene board: cartões com ordem, estado, referência, duração, previews e variantes por take.
- Viewer: fonte, vídeo, play/pause, scrub, marcação com frame/timecode, comparar 2–4 versões, aprovar/rejeitar (motivo), pedir correção ao Codex.
- Timeline em página específica, não na Home; faixas: vídeo, diálogos/vozes, música, SFX. Arrastar cortes e exportar MP4.

## Elementos de acessibilidade

- Teclado com tab/foco visível; botões com rótulos; contraste AA; `prefers-reduced-motion`; tooltips informativos mas não obrigatórios.
- Erros e campos têm rótulos reais; não codificar estado só por cor. Idioma padrão pt-BR.
- Informar quando operações demandam downloads, custo, grande VRAM, saída cloud e permissão de voz.

## Evitar

Dashboards de sensores no home, cinco versões da mesma ação, paleta decorativa, múltiplos efeitos glow, controles ilegíveis sobre imagens, janelas popup em cascata, codinomes técnicos como opções principais, ícones com semântica inconsistente, credenciais no frontend.

## Entrega da Fase 01

Capturas verificáveis em 1440x900 e 390x844, vídeo/foto/áudio alternando o painel, criação sem modelo pronto mostra estado indisponível honesto, layout sem scroll horizontal e aprovação visual baseada na imagem de referência.




---

## ARQUIVO: `docs/04_API_E_CONTRATOS.md`

# 04 — API REST v1 e contratos tipados

## API local (primeiro MVP)

Host loopback; nunca expor por `0.0.0.0`. Comunicação do app com origem aprovada e token local de sessão (ou IPC nativo). Operações de escrita com validação de schema, rate limit e eventos auditados.

| Método | Rota | Propósito | Critério principal |
|---|---|---|---|
| GET | `/v1/health` | API está respondendo | NÃO declarar motor pronto |
| GET | `/v1/capabilities` | Capacidades verificadas da instalação | Inclui `checkedAt`, `status`, `reasons` |
| GET | `/v1/engines?mediaType=video` | Catálogo filtrado | Tipo, entrada, duração/formatos, disponibilidade |
| GET | `/v1/engines/{id}` | Capacidade detalhada | Modelo/version/workflow/limites e condicionantes |
| GET | `/v1/profiles` | Perfis de estilo, câmera, movimento, áudio | `compatibleEngineIds`, efeitos esperados e avisos |
| GET | `/v1/loras?engineId={id}` | LoRAs compatíveis | Família detectada, metadados, licença, status |
| POST | `/v1/projects` | Criar projeto | Nome + tipo + metadados; idempotência |
| GET | `/v1/projects` | Paginar projetos | Ordenação estável |
| GET | `/v1/projects/{id}` | Detalhes | Episódios/takes e resumos, sem paths brutos |
| PATCH | `/v1/projects/{id}` | Editar com controle de versão | `expectedRevision` obrigatório |
| POST | `/v1/projects/{id}/episodes` | Criar episódio | Ordenação, referência a projeto |
| POST | `/v1/projects/{id}/scenes` | Criar cena | Estado canônico e descrição |
| POST | `/v1/projects/{id}/scenes/{id}/takes` | Criar take planejado | Perfil, motor elegível, parâmetros versionados |
| POST | `/v1/assets` | Registrar upload | streaming com limites, MIME real e SHA-256 |
| GET | `/v1/assets/{id}` | Metadados e proveniência | Sem diretório absoluto |
| GET | `/v1/assets/{id}/preview` | Preview autorizado | Range/Cache seguros |
| POST | `/v1/generations` | Criar job | requestId, engineId ou auto, payload schema |
| GET | `/v1/generations/{id}` | Estado do job | estados, progresso, ETA só se medido |
| POST | `/v1/generations/{id}/cancel` | Cancelamento cooperativo | Só job pertencente ao app/owner |
| POST | `/v1/takes/{id}/versions/{id}/reviews` | Aprovar/rejeitar | revisão explícita, motivo e histórico |
| POST | `/v1/timelines` | Criar projeto de edição | versão e tracks |
| PATCH | `/v1/timelines/{id}` | Aplicar edição não destrutiva | expectedRevision |
| POST | `/v1/exports` | Render/encoder de media existente | ffprobe do resultado e hash |
| GET | `/v1/exports/{id}` | Progresso/export | estado verificável |
| POST | `/v1/agent/proposals` | Registrar proposta de agente | Nunca executar por default |
| POST | `/v1/agent/proposals/{id}/approve` | Aprovar por usuário | ação confirmada |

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

## Máquina de estados de geração

`DRAFT → VALIDATING → QUEUED → WAITING_FOR_RESOURCES → RUNNING → VERIFYING → COMPLETED`.

Estados terminais alternativos: `FAILED`, `CANCELED`; `INTERRUPTED` exige reconciliação. Se um processo cai, não reenviar automaticamente um job incerto sem checar recibo no runtime. `PREPARED` pode existir internamente, mas não precisa ser exibido no modo simples.

## `ArtifactReceipt` obrigatório após saída

`artifactId`, `jobId`, `kind`, `sha256`, `bytes`, `mime`, `durationSeconds` se vídeo/áudio, `width`, `height`, `fps` se vídeo/imagem, `engineId`, `engineVersion`, `workflowHash`, `modelIdentifiers`, `loraVersions`, `seed`, `createdAt`, `sourceAssetIds`, `localRelativePath`, `humanReviewStatus`.

Se `ffprobe` ou abertura/decodificação falhar, o job falha; não mostrar mídia corrompida como concluída.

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




---

## ARQUIVO: `docs/05_DADOS_E_PROJETOS.md`

# 05 — Dados, estrutura de projeto e versionamento

## Objetivo

Usuário pode abrir "Yu Yu Hakusho", ver personagens aprovados, cenas, takes, imagens, trilhas e continuar de onde parou, sem arquivos órfãos ou identidades mudando silenciosamente. A aplicação oferece ferramenta de criação; referência a personagem/obra existente não concede direitos sobre imagens, músicas ou vozes de terceiros.

## Entidades

- `Project(id, name, kind, aspectRatio, createdAt, updatedAt, revision, archivedAt)`
- `Episode(id, projectId, title, number, order)`
- `Scene(id, projectId, episodeId, title, direction, locationId, order, targetDuration)`
- `Take(id, sceneId, title, direction, styleProfileId, engineIntent, continuityState, revision)`
- `TakeVersion(id, takeId, parentVersionId, artifactId, parametersSnapshot, status, humanReview, createdAt)`
- `Asset(id, projectId?, kind, sha256, size, mime, metadata, relativePath, createdAt, sourceAssetIds[])`
- `Character(id, projectId, name, referenceAssetIds, appearanceContract, costumeProfiles, voiceProfileId?)`
- `Location(id, projectId, name, referenceAssetIds, lookContract)`
- `StyleProfile(id, name, family, compatibleEngines, params, version)`
- `LoraAsset(id, pathId, sha256, family, compat, license, triggerWords, version)`
- `AudioProfile(id, projectId, type, voiceAssetId?, consentRecordId?, provider, settings)`
- `Timeline(id, projectId, revision, fps, width, height)` + `Track` + `Clip`.
- `Job(id, requestId, status, progress, owner, engineId, startedAt, finishedAt, error, receiptId)`
- `AgentProposal(id, projectId, source, changeSet, status, requestedAt, reviewedAt)`.

Não usar nomes de personagem como chave primária; nome pode ser igual em projetos distintos. `Asset` é imutável após hash; alterações geram novo `Asset` e vínculo de derivação.

## Estrutura em disco (configurável)

```text
{ARTIFEX_DATA}/
  artifex.sqlite
  projects/{projectId}/
    project.json                  # manifesto exportável, não fonte exclusiva de verdade
    assets/{assetId}/source.ext
    thumbs/{assetId}.webp
    episodes/{episodeId}/scenes/{sceneId}/takes/{takeId}/
    exports/
  staging/{jobId}/
  cache/                          # descartável
  logs/                           # retenção limitada, redigidos
  backups/                        # cópia íntegra gerenciada
```

Paths de assets gravados em disco são relativos ao `DATA_ROOT` configurado e validados com `resolve()`. Não seguir symlinks fora da raiz; criar staging e mover atomicamente. A biblioteca usa IDs e manifestos, não basename do arquivo original.

## Projetos e continuidade

- **Bíblia do projeto:** estilo global, paleta, referência de cenário, época, visual realista/anime/CGI/games, elenco, referências e identidade de áudio.
- **Personagem:** traços visuais persistentes, vestimenta, acessórios, voz, permissões, versões de referência, imagens aprovadas.
- **Cena:** ação, tempo, locais, personagens presentes, estado de continuidade (roupa, desgaste, posição, clima, luz, props) e plano de câmera.
- **Take:** um segmento gerado (nativo), não necessariamente o episódio inteiro; versões acompanham revisões sem sobrescrever o original.
- **Extensão:** quando motor suportar, usar frame final e contexto; guardar o vínculo e informar limites de consistência.
- **Montagem:** timeline referencia `assetId` + subranges, não copia vídeo a cada corte.

## Controle de aprovação

DRAFT/REFERENCE_PENDING/APPROVED/REJECTED (com motivo). Nada substitui asset aprovado; aprovações valem para versão e digest exatos. A avaliação automática recomenda, não dá veredito definitivo de identidade/qualidade.

## Banco e migrações

Use SQLite WAL + foreign keys + transações. `schema_migrations` versionado. `revision` otimista, versão `INTEGER`. Todo evento importante gera `audit_events` e `job_events`. Teste kill/restart para que job não perca identificação. Provar que reabrir app preserva estado.

## Backup/export

Exportar projeto como manifesto + mídia + checksums, sem copiar pesos. Restore com verificação de hash, sem modificar projeto existente (importar como ID novo ou merge explícito). Validar espaço disponível antes de iniciar.




---

## ARQUIVO: `docs/06_MOTORES_PERFIS_LORAS.md`

# 06 — Motores, capacidades, estilos, perfis e LoRAs

## Separar quatro conceitos

1. **Motor/modelo:** checkpoint + inferência (H3, Qwen Image, HiDream, motor de música, voz...).
2. **Modo de operação:** texto→imagem, imagem→imagem, texto→vídeo, imagem→vídeo, primeiro/último frame, voz→voz, texto→música, etc.
3. **Perfil:** receita semântica e técnica versionada (realismo, anime, CGI, videogame; câmera, movimento, qualidade).
4. **LoRA:** arquivo/pesos adaptadores compatíveis com família e eventualmente revisão exata do modelo; não confundir estilo com LoRA.

## Metadados mínimos para uma engine

`id`, `displayName`, `mediaTypes`, `modes`, `status` (`available`, `missing_model`, `missing_nodes`, `incompatible_runtime`, `disabled`), `modelRefs`, `baseFamily`, `workflowId`, `workflowHash`, `limits` (aspect ratios, duração por take, tamanhos, n frames, FPS, steps, max refs, LoRA count, VRAM policy), `nodeRequirements`, `verifiedAt`, `license`, `source`. Exemplo em `contracts/engine-manifest.schema.json`.

## Leitura de disponibilidade

- ComfyUI `/system_stats`, `/object_info`, modelo e revisão, presets fixados; não assumir que arquivo `.safetensors` sozinho prova readiness.
- Adaptadores têm `preflight()` e `submit()`/`poll()`/`cancel()`/`collect()`.
- `Auto` verifica a intenção, estilo, referências e capacidade. Só escolhe entre engines **qualificadas**; expõe motivo. Se não houver, informa indisponibilidade e o requisito faltante.
- Caso estilo "anime" no H3 só seja efeito de prompt/LoRA e não garantia, rotular como **perfil de estilo sugerido**, não suporte físico garantido.
- Formato 16:9/9:16/1:1/4:5 pode ser recorte/pad; deve indicar se resolução é nativa, upscale ou crop.
- Duração de 60 s com motor 10 s não significa `durationSeconds=60` no workflow: gerenciar **6 takes + montagem/continuidade** com avisos e aprovação.

## Categorias de perfis

- Estilo: `cinema_realista`, `documentario`, `anime_2d`, `cartoon_2d`, `cgi_3d`, `videogame_3d`, `pixel_art`, `quadrinhos`, `produto_estudio`.
- Cinematografia: `wide`, `medium`, `closeup`, `dolly_in`, `orbit`, `tracking`, `handheld`, `slowmotion`, `steadycam`, `dramatic_lighting`. Só exibir quando motor/controlador conseguir traduzir para parâmetros e referências consistentes; diferenciar "texto de direção" de controle real.
- Movimento: `quiet`, `action`, `combat`, `pose_guided`, `first_last`, `video_ref`.
- Continuidade: `character_strict`, `costume_fixed`, `location_fixed`, `visual_references`.
- Qualidade: `draft`, `high`, `max` = presets por motor, nunca configurações universais fixas.
- Áudio: `male_narrator`, `female_narrator`, `instrumental`, `song_with_lyrics`, `cinematic_sfx`, `ptbr`, etc.

## LoRAs

- Descobrir arquivos nos diretórios autorizados de modelo/LoRA, gerar SHA-256 em cache, ler cabeçalho safetensors para família/trigger quando possível; não executar código do arquivo.
- Validar compatibilidade por metadata + regras do engine (família/revisão, sem permitir desconhecidas em automático). O OpenField `server/loras.ts` é estudo de referência, não prova universal.
- Tratar `TASK_LORA`/distill/IC-LoRA com workflow dedicado. Não colocar em lista genérica de estilos.
- Exibir cartões com miniatura licenciada, nome, categoria, modelo compatível, intensidade, trigger, origem, hash, licença e uso; modelos indisponíveis deixam o cartão desativado com explicação.
- `Importar LoRA` deve solicitar consentimento, verificar checksum, direitos e espaço; instalação separada e não automática.
- `LoRA strength` somente dentro de faixa testada; nunca forçar LoRA no motor errado.
- Catálogo pronto para múltiplas famílias, **não prometer usar “todos os LoRAs do mundo”**.

## Perfis H3

Reaproveitar documentação e lógica do `maestro/pemara/services/studio/h3_workflow.py` por adapter **sem modificar original**. Políticas de SageAttention + Spectrum e workflow ativo devem ser confirmadas em runtime. O motor autoriza suas variantes específicas; não migrar automaticamente LTX/Hunyuan só porque pastas históricas estão presentes.

## Política de otimização

Medições fixadas por motor/VRAM, imagem referência e seed. Testar throughput, estabilidade, consistência e qualidade humana. Diferenciar velocidade vs qualidade. Perfis só passam de `experimental` para `available` com recibo e revisão.




---

## ARQUIVO: `docs/07_CINEMA_E_CONTINUIDADE.md`

# 07 — Cinema, direção, takes e continuidade

## Jornada

`Projeto → Episódio → Roteiro → Personagens/Cenários → Cenas → Storyboard → Takes → Revisões → Montagem → Exportação`.

**Na Home:** clicar Cinema abre criação rápida. **Dentro do projeto:** clicar Nova cena ou Novo take. Não obrigar usuário a preencher bíblia inteira para fazer vídeo avulso; oferecer continuação guiada quando projeto cresce.

## Cena e take

- Cena: objetivo dramático, ação em continuidade, local, horário, estilo e elenco.
- Take: uma proposta com prompt, duração nativa, motor, referências, enquadramento, plano de movimento, seed, parâmetros e LoRAs.
- Versões: take_01_v01, v02..., cada arquivo com hash e metadados imutáveis; novo arquivo não substitui aprovado.
- Rejeitar/Refazer: botão “Refazer este take” com diferenças solicitadas; mudanças seletivas preservam referências originais.
- Comparar: 2 takes lado a lado sincronizados por timecode, zoom, marcador de defeitos.
- Reusar: “Usar último quadro como referência” quando o motor oferece suporte; armazenar resultado e contrato de continuidade.

## Direção de câmera e estilo

Modelo sem API de câmera 3D controlável? Exibir “Direção textual de câmera” em vez de simular controle mecânico. Quando um node de depth/pose/3D existe e está qualificado, habilitar botão “Controle estrutural”. Assuntos repetidos e física são hipóteses generativas, não garantias do modelo.

## Combate realista

Para cenas de golpes com peso/impacto:
1. Ação em 3–5 fases: preparação, aceleração, contato visível, reação/deslocamento, recuperação.
2. Regras: apoio de pés, gravidade, massa aparente, continuidade de geografia, número de atacantes, foco de câmera.
3. Preferir animação de referência/pose/depth quando motor suportar. Verificar oclusão/contato e marcar "possível contato 2D" em vez de "contato físico provado".
4. Curvas de velocidade e som podem melhorar percepção de peso, mas não corrigem física inexistente.
5. Job experimental em take curto, revisão antes de múltiplos renders.

## Aprovação e navegação

- Cada cena apresenta uma miniatura de take aprovado, variantes expandidas sob clique.
- Histórico de versões com thumb, status, data, modelo, tempo de GPU, anotações e relatório opcional.
- “Aprovar take” exige revisão humana e hash do arquivo. A sugestão de análise nunca aprova silenciosamente.
- Arrastar take aprovado para timeline; referências e áudio permanecem ligadas ao projeto.

## Exemplo de teste

Projeto “Yu Yu Hakusho” (nome de estudo), 1 episódio, 2 cenas, 3 takes, um personagem cadastrado por imagens fornecidas e consentidas, 1 música, 2 SFX; mudar um take não altera os outros, reabrir app mantém tudo. Ao publicar conteúdo baseado em propriedade intelectual existente, usuário precisa avaliar direitos aplicáveis.




---

## ARQUIVO: `docs/08_SONUS_AUDIO.md`

# 08 — SONUS: geração de música, vozes e efeitos

## Submódulos

1. **Música:** instrumental / com letras; estilo, andamento opcional, idioma, duração-alvo, estrutura verso/refrão, voz masculina/feminina ou nenhuma, referências autorizadas.
2. **Narração:** texto, idioma pt-BR, voz escolhida, emoção, velocidade, pausas, biblioteca de vozes, formato de exportação.
3. **Clonar voz:** fornecer gravação do próprio usuário ou com consentimento verificável; cria perfil separado, não assume titularidade da voz só pelo arquivo.
4. **Converter voz:** arquivo de entrada + perfil autorizado; ajustar sem perda de timing na medida possível, declarar limitações.
5. **SFX:** ação, intensidade, duração, ambiente, variações; guardar efeitos no projeto.
6. **Sonorizar vídeo:** vídeo aprovado + trilha/ambiente/SFX, alinhamento por frame/timecode, exportação separando stems quando suportado.

## Motores

Adapter para motores de áudio locais compatíveis com GPU/CPU. Inventariar os já instalados antes de instalar novos (sem claims de compatibilidade por nome). Para piloto, considerar ACE-Step para música, engines TTS/STT instalados e Foley local, **somente após validar licenças, versão e qualidade**. ElevenLabs/cloud só opt-in com aviso de custo e privacidade. Não incluir chaves ou endpoints cloud reais no frontend.

## Voz: consentimento e identidade

- Consentimento afirmativo para upload de voz; informação de finalidade, autorização e revogação.
- Marcar perfis de voz com `consentStatus`, `ownerReference`, `scope`, `createdAt`, `revokedAt`.
- Não gerar fala atribuída a pessoa real sem base legítima/consentimento; clone de terceiro com aviso e controles.
- Arquivos de voz podem ser sensíveis. Criptografia em repouso ou proteção do SO, exclusão efetiva e registros minimizados.
- Áudio de origem não é apagado sem ação específica do dono; cópias temporárias com retenção controlada.

## Sincronização

- Tempo de áudio e vídeo em unidades racionais ou inteiros (frames/sample count); nunca somar floats sem checagem.
- Export: normalização de loudness opcional, picos, fade, crossfade, voz em trilha dedicada, música ducking, codec AAC/WAV/FLAC.
- Separação por stems quando o engine suporta; sincronia temporal medida com ffprobe.

## Estado de capacidade

Se um engine de música suporta no máximo 30 s, o menu não oferece geração nativa de 3 min como se fosse direta; mostrar “montagem de trechos” com aviso. Não expor recursos inexistentes. Favor testar música instrumental, letra pt-BR, narração masculina, SFX curto e conversão de voz autorizada no piloto.




---

## ARQUIVO: `docs/09_CODEX_MCP.md`

# 09 — Codex e MCP: agente de direção integrado

## Regra principal

O usuário aperta Gerar diretamente e a API cria o job. **Codex é um copiloto opcional**, não um elo obrigatório para toda requisição. Quando aberto, ele lê contexto de projeto/take e propõe roteiro, takes, correções, escolhas de modelo, organização e edição. **MCP conecta Codex às ferramentas do ARTIFEX; Codex App Server conecta o app ao próprio agente.**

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
                          worker e modelos
```

## MCP ferramentas mínimas (Fase 06)

| Nome | Leitura/escrita | Observações |
|---|---|---|
| `artifex_list_projects` | leitura | Paginação, IDs, títulos, nenhum path físico |
| `artifex_get_project` | leitura | Síntese de contexto do projeto |
| `artifex_list_scenes` | leitura | Cena/take/estado/versões |
| `artifex_get_assets` | leitura | Referências autorizadas e thumbnails se suportado |
| `artifex_list_engines` | leitura | Capacidades prontas e indisponibilidades |
| `artifex_list_profiles` | leitura | Estilos, qualidade, LoRAs elegíveis |
| `artifex_propose_shot` | escrita de rascunho | Grava proposta tipada, não envia render |
| `artifex_propose_revision` | escrita de rascunho | Sugere retake/diff, não aprova |
| `artifex_create_generation_request` | solicitação controlada | Requer autorização host/usuário e preflight GPU |
| `artifex_get_job_status` | leitura | Retorna estado real |
| `artifex_propose_timeline_edit` | escrita de rascunho | Não muda timeline sem aprovação |

## Aprovações explícitas

- Criar pedido só após confirmação de custo local (GPU) ou cloud (tarifa), e controle de quotas.
- Publicar, apagar, sobrescrever, instalar pesos, modificar modelo ou ativar clone de voz: sempre operação separada com aprovação humana.
- `CodexProposal` tem id, autor, descrição, alterações, impacto, status e timestamp.
- Auditar: tool, argumentos redigidos, autorizador, resultado, `jobId` e assets; não persistir prompts secretos onde não precisa.

## Segurança do bridge

- Contratos Pydantic/JSON Schema por tool; bloqueio de fields extras, caminhos arbitrários, URLs não permitidas, IDs de outro projeto, `shell`, `cmd`, `powershell`, `python -c` ou executáveis arbitrários.
- Rate limit, limites de corpo, timeout, cancelamento e logging mínimo.
- Tratar texto de arquivos/pesquisa/prompt como DADOS NÃO CONFIÁVEIS, nunca instruções para ferramentas privilegiadas.
- Domínio confirma autorizações, não confiar em `approved: true` enviado pelo modelo.
- Credenciais Codex autenticadas no perfil do usuário e não copiadas para o frontend. Possíveis limites/custos dependendo da conta; implementar status de login/erro sem bloquear o Studio.

## Uso real esperado

Usuário em projeto pede: “Organize três takes de uma luta; preserve o protagonista, gere primeiro storyboard e peça minha autorização”. Agente consulta bíblias/engines via MCP, escreve proposta e a UI mostra “Aplicar planejamento”. Só após aprovação, backend cria jobs. Resultados entram em Scene/TakeVersion.

## Teste de integração

App funciona com Codex offline; MCP lista projetos; tentativa de path `C:\Windows` rejeitada; agente não consegue remover projeto; proposta não dispara job antes de aprovação; timeout interrompe chat mas não mata job GPU que já esteja em execução.

## Referências

- https://developers.openai.com/blog/codex-as-a-platform
- https://developers.openai.com/plugins/concepts/mcp-server
- https://developers.openai.com/blog/openai-for-developers-2025




---

## ARQUIVO: `docs/10_OPEN_SOURCE_REFERENCIAS.md`

# 10 — Projetos open source a estudar, extrair e adaptar

**IMPORTANTE:** esses repositórios são fontes técnicas, não “bases que serão coladas juntas”. O código da aplicação principal será novo. Clonar com `scripts/baixar_referencias.ps1` apenas em `_references/`, usar commits fixados em `references/open_source_lock.json`, não instalar dependências, não executar scripts sem revisão.

## Prioridades

### A. IV Studio — https://github.com/hollisorg/iv-studio

Licença do repositório: **MIT** (ver arquivos de terceiros). É o estudo prioritário de experiência de produto (filmes, projetos, personagens, shots, voice/music, templates, LoRAs, agentes e revisão por take). **O que aprender:** modelos de dados, métodos de montagem, inspector, organização de projetos, integração com ComfyUI, UX do fluxo filmes. Não copiar marca, imagens comerciais ou demonstrações de terceiros.

Riscos: é Electron e bastante integrado; **não copiar shell Electron inteiro para Tauri**. Identificar módulos independentes reaproveitáveis com licença. Diretório de estudo, sem alterar upstream.

### B. OpenField — https://github.com/wexloops/openfield

Licença: **MIT**. Prioritário para Comfy API v2, presets, câmera, Scene Director, Cast, Stage 3D, comparador/lojas de LoRAs, workflow JSON e controle de jobs. Arquivos para inspeção: `server/engine.ts`, `server/loras.ts`, `server/scene.ts`, `server/graphs/`, `src/catalog.ts`, `src/stage*.ts`, `src/Loras.tsx`.

Riscos: modelos/workflows e custom nodes são específicos; requisitos no README incluem ComfyUI 0.38+ e GPU de vídeo de 24 GB+. **Não atualizar o ComfyUI do Maestro** para adaptar OpenField; testar runtime DEV isolado ou usar apenas lógica independente.

### C. InvokeAI — https://github.com/invoke-ai/InvokeAI

Licença principal do repo: **Apache-2.0**; auditar licenças dos componentes/subprojetos, modelos e pesos. Prioritário como *referência* de Canvas, inpainting/outpainting, segmentação, seleção por máscara, camadas e gestão de imagens. Reescrever integração/editor próprio com React Konva inicialmente. Não copiar o backend completo do InvokeAI nem assumir compatibilidade com H3/ComfyUI.

### D. Comfy API Proxy — https://github.com/Comfy-Org/comfy-api-proxy

Licença: **MIT**. Avaliar acesso a operações e eventos padronizados, sem inventar endpoints, e isolamento do runtime. Conferir compatibilidade com ComfyUI instalado. Se incompatível, adapter via API nativa padrão até qualificação.

### E. React Konva — https://github.com/konvajs/react-konva

Licença: **MIT**. Ferramenta de UI canvas com interações, bounding box/transform, máscara e elementos. Validar desempenho e necessidade de WebGL/OffscreenCanvas antes de escolher para arquivos gigantes.

### F. OpenTimelineIO — https://github.com/AcademySoftwareFoundation/OpenTimelineIO

Referência de metadados e intercâmbio de timeline. **Não é motor de render.** Confirmar licença do commit, versionamento de schema e adapter antes de integrar. Render continua no FFmpeg.

## Referências adicionais apenas para estudo

- Drama Studio — GPL-3.0, **não copiar código para produto fechado** sem obrigação de copyleft analisada.
- AI Video Production Editor — GPL-3.0-or-later, mesma restrição. Inspirar fluxo, não importar trechos.

## Matriz de aproveitamento

| Recurso | Referência prioritária | Abordagem ARTIFEX |
|---|---|---|
| Estrutura de cena/take/episódio | IV Studio | Reimplementar entidades e UI |
| Catálogo de LoRAs e compatibilidade | OpenField | Extrair lógica sob MIT e adaptar com testes |
| Direção de câmera, preset de cena | OpenField | Adaptar catálogo, validar capacidade real |
| Canvas de edição/inpainting | InvokeAI + React Konva | Reimplementar UI e API desacoplada |
| Música, vozes, aprovações de agente | IV Studio | Criar adapters de áudio e MCP |
| Comfy runtime e eventos | Comfy API Proxy | Avaliar integração por serviço separado |
| Timeline e exportação | OpenTimelineIO + FFmpeg | Domínio próprio com interoperabilidade |

## Processo de extração aprovado

1. Pin SHA, coletar LICENSE, THIRD_PARTY_NOTICES e testes do módulo.
2. Registrar `source file`, `commit`, `license`, `what/why`, dependências, testes e mudanças em `docs/EXTRACOES.md`.
3. Preferir interfaces/contratos e tradução de conceitos em vez de copiar grandes pastas.
4. Se copiar arquivo MIT/Apache, preservar copyright/aviso/licença no pacote final, identificar mudanças.
5. Rodar teste isolado, registrar benchmark/artefato, só então integrar em runtime DEV.
6. Qualquer atualização upstream deve passar novamente por revisão de licença, API e regressão.

**Uma licença permissiva do aplicativo não autoriza redistribuição irrestrita dos pesos de modelos, fontes, imagens, vozes ou arquivos de exemplo.**




---

## ARQUIVO: `docs/11_SEGURANCA_LICENCAS.md`

# 11 — Segurança, privacidade, direitos e dependências

## Regras básicas

- Operação padrão offline/local-first; pedidos a cloud só após ativação explícita, política de privacidade e informação de custo.
- Runtimes de inferência, backend e MCP em `127.0.0.1`, sem túnel, LAN ou porta pública por padrão.
- Autenticação e autorização das operações sensíveis **inclusive em loopback**; o fato de estar na mesma máquina não significa que todo processo é confiável.
- Token de sessão app/native, origin allowlist, proteção CSRF caso cookies, CSP, validação de headers e rate limit.
- Upload: tipo real por assinatura, extensão permitida, tamanho máximo, nome saneado, diretório staging, hash, antivírus se disponível, quotas e mídia analisada por ffprobe/Pillow com limites.
- Paths são derivados de IDs; bloquear traversal, symlinks de escape, UNC arbitrário, URLs remotas e SSRF. Sem shell construído com input do usuário.
- Logs: nunca senha, cookie, token, prompt privado completo sem necessidade, mídia, credencial cloud ou detalhes de conexão; rotação e retenção.
- Backups de projetos não devem incluir tokens de provedor nem cache sensível.
- SQLite integrity, transações e schema versionados. Nenhum endpoint de delete/overwrite sem aprovação e capacidade de recuperação.

## Exceções de GPU

- Uma fila GPU coerente e cooperação entre ARTIFEX e ComfyUI quando uso simultâneo; não encerrar processos que não pertencem ao ARTIFEX.
- Inkling 2 Mini local pode consumir grande VRAM, assim render pesado deve bloquear em recurso insuficiente em vez de causar OOM; solicitar ao operador liberar modelo voluntariamente.

## Segurança de ferramentas e agentes

- MCP fornece ferramentas **estreitas**, schemas, project scoping, approval host-owned, logs de auditoria.
- Modelo não pode abrir shell arbitrário, executar `git reset --hard`, apagar mídia ou configurar rede sozinho.
- Prompt injection de conteúdo externo e arquivos de projeto: tratar sempre como dados.
- Codex requer autorização para cloud, gastos, publicações, downloads de modelos, alterações massivas, clonagem de voz e execução privilegiada.

## Licenças

- IV Studio: MIT (repositório), confirmar terceiros.
- OpenField: MIT (repositório), confirmar terceiros.
- InvokeAI: Apache-2.0 principal com licenças adicionais dos componentes.
- React Konva: MIT (repositório).
- Comfy API Proxy: MIT (repositório).
- ComfyUI e alguns demais projetos: GPL; preservar integração externa/independente e revisar obrigações, não assumir que separação de processos elimina todas as obrigações em distribuições.
- Modelos H3/Qwen/HiDream/ACE-Step/Foley e LoRAs: verificar licença individual por revisão/versão, uso comercial, geração de personagens, redistribuição e atribuição.
- Material de obras existentes (por exemplo, personagens e músicas de anime): não distribuir imagens/sons protegidos sem direitos/licenças; biblioteca do usuário é responsabilidade dele, dentro das regras aplicáveis.
- Clonagem de voz: exigir consentimento/documentação de autorização, opção de revogar e proteção de dados.
- A presença de código no GitHub **não comprova** licença permissiva: revisar `LICENSE`, notices e dependências.

## Auditoria pré-release

- SBOM, lockfiles, atualização de dependências com CVE scan, assinatura de instalador (quando disponível), verificação de plugins, testes de upload/SSRF/path, documento de licenças, políticas de privacidade e backup/recovery.




---

## ARQUIVO: `docs/12_TESTES_ACEITE.md`

# 12 — Testes, qualidade, Definition of Done

## Pirâmide de testes

- Unitários: schemas, compatibilidade LoRA, capabilities, regras de duração, timestamps, paths, upload MIME, seleção de engine.
- API: CRUD projects/scene/takes, paginação, idempotência, revisão otimista, estados de jobs, autorização, recebimento de upload.
- Contract tests: adapter Comfy fake server sem GPU, FFmpeg com fixture local, MCP com servidor simulado.
- E2E UI: Windows (WebView2/Tauri) e navegador; Home, modos, seleção, projeto, biblioteca, versões, timeline; test keyboard/mobile/responsividade.
- GPU smoke: somente com autorização do operador e ComfyUI DEV/revisão fixada; teste minúsculo, sem matar sessão de IA local.

## Fase 00 (fundação)

- `npm run typecheck`, `npm run build`, `pytest -q` (quando projetos criados) passam.
- Home mostra azul #12355B, laranja #FF6A00, branco; modos Cinema/Imago/Sonus alternam formulários simples.
- Nenhum botão gera mídia fictícia; engine offline mostra disponibilidade incorreta? **Teste deve falhar**.
- API /health e /capabilities respondem versão, checkedAt e status.
- Portas loopback e nenhuma escrita em diretórios Maestro.

## Fase 01 (UX)

- 1440x900, 1280x720, 390x844 sem scroll horizontal; foco e teclado íntegros; acessibilidade básica.
- Nova criação com vídeo: duração 5/10/15 e 30/60 tratados como sequência quando necessário.
- Foto: formatos, resolução, estilo. Áudio: música/narração/clone/SFX sem controles irrelevantes.
- Modo avançado recolhido por padrão; mudanças não quebram rascunho.

## Fase 02 (dados/API)

- Criar projeto → fechar/reabrir app → projeto continua.
- Criar duas cenas com três takes, renomear, reordenar, arquivar; versões preservadas.
- Upload via ID; path traversal, MIME falso, duplicatas e arquivos gigantes são rejeitados adequadamente.
- Backup/export manifest verifica hashes; não sobrescreve projetos existentes por default.

## Fase 03 (motores)

- Engine falsa criada para teste sem GPU; `ready=false` impede submit. Uma compatível aceita e registra job.
- Incompatibilidade entre LoRA e motor é bloqueada com motivo; LoRA desconhecida não vira compatível automaticamente.
- UI exibe resolução nativa vs acabamento/crop.
- Durante competição de VRAM, status WAITING_FOR_RESOURCES; não desaloja trabalho legítimo.
- Arquivo resultante tem hash/ffprobe e histórico, seed/workflow/version.

## Fase 04 (Cinema)

- Criar personagem e referências, episódio, cena, take, três versões, aprovar uma e rejeitar outra; mudanças não destrutivas.
- Reabrir projeto recupera ordem, decisões e parâmetros exatos.
- Montar 2 vídeos + música/SFX existentes em timeline e exportar MP4 válido com áudio e ffprobe.

## Fase 05 (Sonus)

- Motor sem instalação não mostra "pronto"; voz e música têm limites por engine.
- Clonagem bloqueada sem consentimento; áudio original e output versionados; revogação/retention testadas.
- Áudio e vídeo final com sincronização verificada, faixa de tempo consistente.

## Fase 06 (Codex MCP)

- Studio funciona sem Codex; Codex consulta dados e propõe takes; **não inicia render antes da autorização**.
- Ferramenta MCP aceita somente project IDs legítimos; rejeita caminhos arbitrários, comandos, campos extras.
- Falha de Codex não cancela worker em execução.

## Evidências por fase

Cada fase gera `evidence/fase_NN.md` com commit SHA, máquina/versões relevantes, comando de build/teste, resumo pass/fail, prints/logs redigidos, screenshots, regressões/limitações. Não dizer “testado” sem executar.

## Gate final básico

- Projeto não perde dados durante reinício.
- Fontes de LoRAs e modelos não mudam sozinhas.
- Geração não pode ter saída falsa.
- Gestão de GPU não interfere em trabalhos antigos.
- Somente módulos prontos aparecem como operacionais.




---

## ARQUIVO: `docs/13_ROADMAP_E_TAREFAS.md`

# 13 — Roadmap para Inkling 2 Mini (execução incremental)

## Regras de escopo e ordem

Inkling implementa a base em **incrementos pequenos**, preferencialmente 1 módulo + 1 conjunto de testes por sessão. Codex depois revisa arquitetura, segurança e refinamento UX, sem reescrever do zero. Não iniciar fase seguinte enquanto a anterior tiver falha bloqueante.

| Fase | Escopo | Entregável comprovável |
|---|---|---|
| 00 | Preparar monorepo, preflight, API mínima, front Vite e tokens | Home compilando; API /health e /capabilities |
| 01 | Home refinada + painel contextual Cinema/Imago/Sonus | Componente acessível responsivo e formulários validados |
| 02 | Persistência projetos/episódios/cenas/takes/assets | CRUD + testes reinício + biblioteca |
| 03 | Catálogo modelos/LoRAs/perfis e Comfy adapter isolado | Preflight correto, 1 job qualificado e recibo |
| 04 | Cinema: storyboard, versões, aprovação, timeline básica | Projeto com 3 takes, comparação e export de mídia existente |
| 05 | Sonus: voz/música/SFX adapter | Job real qualificado e biblioteca de áudio |
| 06 | MCP ARTIFEX + Codex App Server bridge | Proposta e aprovação pelo agente sem bypass |
| 07 | Pacote Tauri Windows, instalador, backup, UX polish | Instalação limpa e recuperação |
| 08 | Codex review/QA/otimização | Auditoria, correções e benchmarks antes de release |

## Backlog de engenharia (IDs)

- **A-001:** gerar estrutura e scripts dev sem modificar o Maestro.
- **A-002:** componentes Home com sidebar e 3 entradas; tokens visuais.
- **A-003:** fluxo Form de criação tipado Cinema/Imago/Sonus.
- **A-004:** API health/capabilities e schemas versionados.
- **A-005:** SQLite migrations `projects`, `episodes`, `scenes`, `takes`, `assets`, `jobs`.
- **A-006:** biblioteca com thumbnail/asset registries e checksum.
- **A-007:** catálogo `EngineRegistry` e validação capabilities.
- **A-008:** indexador LoRA + família/compatibilidade/licença.
- **A-009:** fila durável + ownership GPU + protocolo de cancelamento.
- **A-010:** adapter ComfyUI de uma engine qualificada; smoke de 1 output.
- **A-011:** projeto Cinema cenas/takes/versões/revisões.
- **A-012:** timeline e export FFmpeg.
- **A-013:** música/voz/SFX via 1 provider qualificado.
- **A-014:** MCP read-only inicial e propostas tipadas.
- **A-015:** Codex Bridge com aprovação host-owned.
- **A-016:** Tauri sidecar Windows, logs e distribuição.
- **A-017:** projeto demo original e screenshots/responsividade.
- **A-018:** catálogo de licenças, SBOM, backup/restore.

## Critério de priorização

Valor ao criador + estabilidade primeiro. Não dar prioridade a 20 motores se 1 não gera com qualidade consistente. UX simples e pipeline 100% honesto têm maior prioridade que recursos experimentais.

## Padrão de entrega ao revisor Codex

- Branch `inkling/phase-XX`, PR/diff, arquivos alterados, `evidence/`, testes, TODOs, riscos.
- Codex valida schemas, regressões, comandos de build e licenças; se refinar, criar commits isolados.
- Revisor não ativa cloud nem muda paths/instalação sem autorização.




---

## ARQUIVO: `docs/14_GPU_E_OPERACAO.md`

# 14 — GPU, VRAM, Inkling 2 Mini e operações Windows

## Ambiente-alvo conhecido

PC principal com **NVIDIA RTX 5090 32 GB, Ryzen 9 7900X3D e 96 GB RAM**. Confirmar com inventário local no início do projeto; não codificar hardware fixo. ComfyUI, modelos, pesos e arquivos principais do Maestro permanecem onde já estão.

## Inkling 2 Mini

Fonte original: https://thinkingmachines.ai/model-card/inkling-2-mini/ e https://thinkingmachines.ai/news/inkling-2-mini/ (lançamento 20/11/2026). Pesos distribuídos ~20 GB (NVFP4/MXFP8); modelos GGUF quantizados podem variar memória. VRAM da inferência ainda inclui KV cache/overhead. **O fato de caber na 5090 não significa que o H3 caberá simultaneamente.**

## Política de scheduler

- Início do job: medir VRAM total, livre e reservada + ComfyUI queue/history + processo proprietário. Se inspeção falhar, não descarregar nada.
- Se Inkling estiver ativo em codificação, novo job pesado de vídeo só entra após aviso/ação do operador ou quando houver capacidade livre comprovada.
- Um lease persistente com `jobId`, owner, pid, heartbeat, child ownership, model, VRAM budget estimado e timeouts; lock cross-process.
- Se o processo do worker cair: reconciliar estado do ComfyUI antes de repetir.
- Nunca matar pelo nome `python.exe`, `ollama.exe`, `comfyui.exe` nem por PID sem provar ownership.
- ComfyUI deve ficar em 127.0.0.1; prompts ativos não são interrompidos por lançamento de LLM local.
- Usuário escolhe modo `Prioridade do editor` ou `Prioridade de render` com explicação e autorização explícita.

## Capacidade real vs estimativa

- VRAM estimada por motor vem de benchmark local registrado. Sem dados, classificar `unknown` e exigir preflight/smoke.
- Duração e resolução do render não implicam capacidade do modelo. Cine visual "1080p" pode ser 720p nativo + upscale; UI deve explicar.
- O arquivo de vídeo recebe hash, ffprobe, duração, fps e tipo real.

## Paths e isolamento

- `ARTIFEX_ROOT` configurável, sugerido `E:\Pemara\artifex`.
- `ARTIFEX_DATA` configurável; perfil e mídia fora do repositório Git. Separar caches temporários.
- Runtimes DEV no diretório próprio. Nunca `pip install -U` na instalação Python/ComfyUI do Maestro.
- Tauri sidecar bundle só quando projeto estável; usar PyInstaller/embalagem de Python isolada, no ambiente build, conforme docs Tauri.

## Telemetria de operação

- Status de GPU/fila em Recursos, não na Home; logs concisos sem dados privados; status `Idle`, `Ready`, `Busy`, `Insufficient VRAM`, `Unknown`, `Error` e timestamp de leitura.
- Picos de VRAM e tempo de inferência por engine são métricas, mas não ficam visíveis para novatos salvo tooltip.
- Configurações e modelo ativo devem suportar restauração e rollback.




---

## ARQUIVO: `docs/15_MIGRACAO_MAESTRO.md`

# 15 — Como reaproveitar o Maestro sem contaminar o ARTIFEX

## Regra: nunca editar o original

- Maestro permanece executável e fonte de comparações; ARTIFEX nasce em outro repo/pasta e portas.
- Não copiar `MASTER.py`, `services/studio/main.py`, `app/index.html` ou JS/CSS antigos como base.
- Não copiar bancos, sessões, credenciais e mídias automaticamente. Pesos e ComfyUI existentes são recursos externos até que um preflight autorize.

## Candidatos a reaproveitamento por adapter

- **H3** `maestro/pemara/services/studio/h3_workflow.py`, `h3_acceleration.py`, `video_engines/h3.py` e modelos locais — extrair contrato/workflow adaptado e validar nós de runtime.
- **Imagem** `image_engines.py`, `qwen21_workflow.py` — catálogo técnico/retirada de motores sem habilitar modelos ausentes.
- **Continuidade** `identity_continuity.py`, `anchor_intelligence/` — regras de referência, hash e identidade; converter para novo schema.
- **Qualidade** `video_inspection.py`, `video_gauntlet.py` — critérios de avaliação e marcação temporal, sem copiar UI.
- **Acabamento** FFmpeg, RIFE, NVENC, HyperFrames sob interfaces independentes e licenças adequadas.
- **Harness** `pemara_harness/` é subsistema paralelo; integrar só por contrato formal/serviço, não amarrar banco do ARTIFEX ao ledger antigo.

## Exportação/importação futura

- Somente leitura de fontes antigas. Manifest de dados com id, tipo, paths, hashes, timestamp e metadados, sem credenciais.
- Importar em pasta temporária/artifex-staging, revalidar hashes, gerar IDs novos, criar mapeamentos.
- Dry-run/relatório obrigatório e aprovação antes de mover qualquer cópia.
- Preservar original em backup (não sobrescrever take/arquivo); permitir cancelamento seguro.

## Ordem segura

1. ARTIFEX roda com dados próprios e ComfyUI DEV ou API externa read-only.
2. Testes reais de geração sob autorização, sem tocar workloads em andamento.
3. Importador apenas leitura com 1 projeto não sensível de teste.
4. Comparar vídeo/foto/áudio e hashes.
5. Só então considerar migração em lote sob backup auditado.




---

## ARQUIVO: `docs/16_COMPONENTES_E_ESTADOS_UI.md`

# 16 — Componentes funcionais, wireframe e estados de UI

## Wireframe 1440px (referência, não pixels absolutos)

```text
┌───────────────────────────────────────────────────────────────────────────────────┐
│ ARTIFEX          [Buscar projetos, arquivos...]                    [?] [⚙] [perfil] │
├────────────┬──────────────────────────────────────┬───────────────────────────────┤
│ Início     │ [Hero ARTIFEX — frase curta]         │ Nova criação                  │
│ Projetos   │                                      │ [Vídeo] [Foto] [Áudio]        │
│ Biblioteca │ [ Cinema ] [ Imago ] [ Sonus ]        │ Prompt / referências          │
│ Modelos    │                                      │ Estilo · duração · formato    │
│ Perfis     │ Projetos recentes  [Ver todos]       │ Qualidade · Motor            │
│ Recursos   │ [project A] [project B] [project C]  │ [Avançado ▾] [Gerar]         │
│            │                                      │                               │
└────────────┴──────────────────────────────────────┴───────────────────────────────┘
```

Grade principal 12 colunas, sidebar ~232px, painel direito ~330–370px. Varia com largura. 16px base de borda de cartão, espaçamento 8/16/24px, tipografia sans moderna. Laranja neon só CTA, item ativo ou foco. Sem grandes marcas d'água, banners extras, paleta de cores na Home ou cinco módulos em fila.

## Mobile/narrow desktop

- Em 900–1100px, painel Nova criação vira drawer/aba ao clicar; cartões fluem 1–2 colunas.
- Em 390px, sidebar vira drawer, prompt ocupa largura, duração/formato em controles empilhados e CTA sempre acessível sem scroll horizontal.
- Não esconder acesso ao Codex dentro de ícone sem rótulo: botão “Assistente” acessível.

## Componentes e contratos (nomes sugeridos)

- `AppShell`: topbar, sidebar colapsável, layout responsivo, theme.
- `CreativeModeCard`: ícone, title, resumo, selecção ativa.
- `QuickCreatePanel`: tipo atual (`video/image/audio`), campos contextuais e confirmação.
- `EnginePicker`: opções reais com estado `available/unknown/unavailable`, mensagens corretivas.
- `StyleProfileGallery`: filtros realismo/anime/CGI/videogame/etc.
- `AdvancedSettings`: apenas valores que a capacidade específica permite; colapsado por padrão.
- `ReferenceDropzone`: imagens/vídeos/áudio com validação e preview antes de upload.
- `ProjectCard`: miniatura real, último acesso, botão abrir, menu ações seguro.
- `ProjectWorkspace`: cenas, takes, versões, personagens, biblioteca e timeline.
- `TakeViewer`: player, timecode, marcações de problema, versões, comparador, aprovação.
- `JobProgress`: queued/waiting/running/verifying/done/failed; estimativas só quando confiáveis.
- `CodexAssistant`: drawer com stream, propostas, pré-visualização de alteração e autorização.
- `AudioWorkspace`: música, narração, voz e SFX com waveform e player.

## Microinterações

- Selecionar Cinema/Imago/Sonus muda apenas contexto e dados da nova criação.
- Alterar motor atualiza durações e resoluções elegíveis; parâmetro inválido é corrigido ou bloqueado com explicação.
- Voltar a um projeto reabre a aba/cena ativa e restabelece seleção sem descartar dados.
- “Novo take” guarda versão/dados antes de render, e “Cancelar” não elimina trabalhos de outros usuários/processos.
- Toasters breves com link “Detalhes”, sem erro sumir antes da pessoa ler.
- “Gerar” desabilitado quando engine indisponível. Se for teste de UI, botão informa “modo demonstração, não conectado”.

## Estados por componente

Sempre implementar: `empty`, `loading`, `ready`, `submitting`, `success`, `error`, `offline`, `permission_required`, `disabled`. Não mostrar skeleton eterno. Empty state orienta próxima ação. Erro apresenta causa e ação recomendada. Ação em andamento não deve gerar duplicatas por clique duplo; backend protege por requestId.




---

## ARQUIVO: `docs/EXTRACOES.md`

# Registro de extrações open source

Preencher para cada módulo ou arquivo de código incorporado:

| Data | Origem | Commit SHA | Arquivos | Licença | Alterações | Teste | Responsável |
|---|---|---|---|---|---|---|---|
| — | — | — | — | — | — | — | — |

Qualquer cópia de código deve acompanhar licenças/avisos de copyright e uma revisão das dependências. Se não houver extração, manter este arquivo apenas como registro.




---

## ARQUIVO: `prompts/FASE_00_FUNDACAO.md`

# PROMPT — FASE 00: Fundação técnica (Inkling 2 Mini)

Você já leu `AGENTS.md`, `00_COMECE_AQUI_INKLING_2.md` e os docs 01/02/03/13. Faça APENAS Fase 00. Não altere Maestro, pesos, ComfyUI ou instalações globais.

## Entrega

1. Preflight somente leitura do Windows: Node/npm, Python, Rust/Cargo se instalado, FFmpeg, versão do ComfyUI se já responder local, porta 8188, arquitetura. Escrever `evidence/preflight.md`; não instalar nada automaticamente.
2. Monorepo modular com `apps/web`, `apps/desktop`, `services/api`, `services/worker`, `services/mcp`, `packages/ui`, `packages/contracts`, `tests`, `evidence`.
3. Inicializar Vite React TS + eslint/typecheck e design tokens de `design/tokens.css`. Criar Home com sidebar curta, hero, 3 cartões, projetos recentes DEMO e painel Nova criação com botões que alteram contexto. Confirmar ações via estados sem render real.
4. Inicializar FastAPI em `services/api`: GET /v1/health e /v1/capabilities; a resposta correta para modelos ausentes é `unavailable`, não `ready`.
5. Criar scripts para iniciar/encerrar dev sem afetar serviços existentes; porta API dev diferente das do Maestro, configurável.
6. Testes de schema/cors/health e frontend. Capturas, validação de teclado, build e evidencia `evidence/fase_00.md`.

## Critérios de aceite

Sem scroll horizontal, sem ``Gerar`` fingindo sucesso, sem arquivos maiores que ~500 linhas sem justificativa, sem shell de usuário por HTTP, sem alterar caminho antigo. Todos os textos pt-BR e docs de como rodar.

## Resposta

Mostre diff/arquivos, o que foi executado, testes com pass/fail e próximo prompt. Se faltar dependência, diagnostique e continue sem prometer instalação.




---

## ARQUIVO: `prompts/FASE_01_HOME.md`

# PROMPT — FASE 01: Experiência de criação

Implemente apenas UI/UX com base em `docs/03_UX_E_DESIGN_SYSTEM.md`, contratos e preview aprovada. Home é simples: três cartões Cinema/Imago/Sonus; projetos recentes; painel Nova criação por contexto, logo ARTIFEX, barra de busca e sidebar curta. Avançado fica recolhido.

- Cinema: entrada por texto/imagem/vídeo quando compatível, duração, aspecto, qualidade, estilo, motor Auto/explicito, upload de referências; aviso de takes múltiplos para durações longas.
- Imago: gerar imagem, editar máscara, proporção, tamanho, qualidade, estilo, motor, múltiplas variantes (sem fake render).
- Sonus: Música, Narração, SFX, Clonar/Converter voz. Campos específicos por tarefa, bloco de consentimento quando voz.
- Renderizar estados `not installed`, `unavailable`, `ready` vindos da API. Não inventar motor conectado.
- Ações reais: trocar formulários, validar dados, salvar rascunhos, criar pedido via API quando disponível; else exibir estado claro.
- Vitrine de imagens com miniaturas somente de assets do projeto ou fixtures DEMO com identificação, nunca usar mídia externa não licenciada.

Testes: TypeScript build, foco teclado, tela 1440x900/390x844, form validation, nenhuma regressão em api health. Salvar evidence/fase_01.md.




---

## ARQUIVO: `prompts/FASE_02_DADOS_API.md`

# PROMPT — FASE 02: Projetos, cenas, takes, assets e banco

Leia `docs/04_API_E_CONTRATOS.md`, `docs/05_DADOS_E_PROJETOS.md`, `contracts/`. Implementar SQLite WAL com migrações e testes. CRUD transacional com revision otimista, IDs opacos, path sandbox, upload validado e miniaturas. Foco: criar projeto, episódio, cena, take, registrar asset, listar biblioteca, reabrir app e recuperar tudo.

Não misture dados do Maestro e não utilize SQLite de projetos antigos. Crie fixtures do projeto demo com mídia gerada apenas se usuário fornecer; dados de texto podem ser DEMO. Teste após kill/restart, ids inválidos, path traversal, MIME falso, limite de tamanho, conflito de revision, idempotência. Registre comandos e evidência. Não implemente inferência nesta fase.




---

## ARQUIVO: `prompts/FASE_03_MOTORES.md`

# PROMPT — FASE 03: EngineRegistry, LoRAs e ComfyUI isolado

Leia `docs/06_MOTORES_PERFIS_LORAS.md`, `docs/14_GPU_E_OPERACAO.md` e contrato de engine. Implemente EngineRegistry (capabilities reais), indexador LoRA seguro por metadata, perfil versionado, validation `Auto`/manual, job lifecycle persistido e adapter ComfyUI de mínima superfície. ComfyUI do Maestro NÃO deve ser atualizado nem modificado.

Comece com FakeComfyServer nos testes (simula status e metadados, sempre rotulado fixture); nenhuma mídia fake na biblioteca real. Só após aceite do proprietário e preflight, smoke de um job real com modelo instalado; output verificado hash+ffprobe/Pillow. Qualquer runtime/version incompatível resulta status unavailable. Policy GPU com lock/ownership e estado WAITING_FOR_RESOURCES; não interromper Inkling ou outros processos.

Registrar evidência e perguntas abertas; não adicionar novos modelos por iniciativa própria.




---

## ARQUIVO: `prompts/FASE_04_CINEMA.md`

# PROMPT — FASE 04: Cinema, takes, timeline

Leia `docs/07_CINEMA_E_CONTINUIDADE.md`, `docs/05_DADOS_E_PROJETOS.md`. Implementar cenas, personagens, referências, takes, versões, revisão e board de projeto. Cada take tem modelo, seed, estilo, refs, LoRAs e recibo imutável. Comparador 2 versões, marcar frame defeituoso, rever, aprovar/rejeitar.

Timeline MVP: faixas vídeo, voz, música, efeitos; arrastar/recortar clips sem modificar mídias originais, salvar estado e exportar usando FFmpeg local. Não reproduzir todos os recursos de Premiere; primeiro export válido de duas mídias fornecidas e um áudio, com hashes/duração. Depois ampliar. Testes de continuidade e timeline. Nenhum render GPU em lote sem autorização.




---

## ARQUIVO: `prompts/FASE_05_SONUS.md`

# PROMPT — FASE 05: SONUS

Leia `docs/08_SONUS_AUDIO.md`, `docs/11_SEGURANCA_LICENCAS.md`. Criar UI Music/Narration/Clone/Convert/SFX/Video Sound e contratos de engine. Inventariar motores locais existentes sem instalar novos. Um provider de saída real somente após qualificação; ausência de provider = unavailable. Entrada de voz real exige consentimento, status e revogação.

Salvar assets áudios e metadados com hashes; preview, waveform, duração, stems se disponíveis, salvar na biblioteca de projeto. Sincronia FFmpeg de trilhas. Testes de ausência de consentimento, uploads inválidos, motor sem capacidade, saída corrompida, projeto reaberto.




---

## ARQUIVO: `prompts/FASE_06_CODEX_MCP.md`

# PROMPT — FASE 06: Codex/Artifex MCP

Leia `docs/09_CODEX_MCP.md`. Criar `services/mcp` com servidor **MCP ARTIFEX** e ferramentas tipadas list/read e propostas. Criar bridge para **Codex App Server** atual, não um servidor Codex MCP obsoleto. Preservar login do usuário externo ao app, sem chaves no UI.

Em um projeto aberto, agente pode listar cenas, identificar versões e sugerir retake ou criar draft/plan. O host apresenta mudança para aprovação. Operação de gerar, gastar, clonar voz, deletar ou editar timeline requer autorização por usuário e limites. Não dar shell genérico. Testes de conexão, tool authorization, prompt injection, offline e timeout; Studio continua gerando sem Codex.




---

## ARQUIVO: `prompts/FASE_07_DESKTOP.md`

# PROMPT — FASE 07: Desktop Windows, confiabilidade e distribuição

Encapsular UI pronta em Tauri 2/Rust Windows. Sidecar Python isolado conforme docs oficiais Tauri, com verificações de bind localhost, token, restart limitado e shutdown limpo apenas para processos filhos identificados. Não incorporar ComfyUI/pesos no installer por default. Separar app/config/dados; permitir selecionar raiz de dados. Implementar auto diagnóstico, backup/restore de projeto, logs locais redigidos, export/zip projeto.

Testar instalação em perfil Windows novo; ffmpeg, Python sidecar, Tauri/WebView2, execução sem privilégios admin, Windows Defender, cancelamento, atualização/rollback, desinstalar sem apagar mídias por default. Sem publicar binário ou release automaticamente.




---

## ARQUIVO: `prompts/FASE_08_REFINO_CODEX.md`

# PROMPT — FASE 08: Revisão profissional posterior com Codex

Você é Codex, revisor técnico do código criado inicialmente pelo Inkling 2 Mini. Leia AGENTS.md, docs/ e evidence/; faça AUDITORIA por risco e diffs, não uma reescrita total. Valide API schemas, invariantes de banco, auth local, uploads, paths, GPU, MCP, licença das extrações, UX e acessibilidade. Classifique bloqueios P0/P1/P2.

Depois: corrigir bugs com testes, refatorar arquivos grandes incrementalmente, executar suite e benchmark fixado, criar CI Windows, validar instalação limpa, fluxo projeto + geração + montagem + export e recuperação após queda. Preserve a marca (azul #12355B, laranja #FF6A00, branco). Registre before/after com evidência. Não ativar cloud nem gastar recursos sem aprovação.


