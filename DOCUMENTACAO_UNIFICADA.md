# PEMARA ARTIFEX — Manual de produto e engenharia

---

Edição consolidada a partir dos capítulos canônicos. O plano de implantação está no capítulo 13 e o roteiro de aceite no capítulo 12.

---

## Fonte [README.md](README.md)

# PEMARA ARTIFEX

Estúdio de criação no navegador com processamento no computador de produção. Na Home, **Cinema** gera vídeos, **Imago** cria e edita imagens, **Sonus** cuida de voz e narração e **Musica** compõe e reproduz faixas. Abra a ferramenta para criar avulso ou escolha um projeto como destino. O Codex recebe os pedidos pelo App Server e aciona as ferramentas do ARTIFEX via MCP.

Para acessar de outro computador, abra o ARTIFEX no domínio Pemara com a conta do Maestro. Os workers e a RTX 5090 ficam na máquina de produção. [Abrir ARTIFEX web](https://artifex.pemaratech.com.br/) · [Operação no domínio](docs/17_WEB_DOMINIO.md)

**Primeira produção.** Em Imago, escolha motor, orientação e resolução. No Cinema, escolha motor, modo, âncoras, estilo e tipo de produção. O painel mostra o progresso do job e a prévia parcial quando o motor a fornece. A Galeria oferece **Adicionar a um projeto**. A cópia preserva o original.

**Dirigir uma cena.** Em Projetos, abra a cena em Estrutura para ver seus takes, personagens e versões. Selecione o personagem e a cena, preencha **Figurino da cena**, escolha até três imagens e clique em **Salvar ficha da cena**. O link **Abrir cena com … no Cinema** leva a direção, o figurino e as referências na ordem salva. Registre os vídeos produzidos como versões. Compare, prepare um quadro de partida, continue a ação e aprove a versão que deve entrar na montagem. A aba **Continuação e edição** reúne a timeline e a conversa contextual com o Codex.

**Esconder um corte.** Em **Continuação e edição → Corte por oclusão**, escolha um par de vídeos consecutivos e clique em **Sugerir corte**. A análise usa FFmpeg e OpenCV no computador de produção. Reproduza a emenda, ajuste os quadros e aplique em uma nova revisão. [Como funciona e limites](docs/07_CINEMA_E_CONTINUIDADE.md#corte-por-oclusão)

Consulte a [matriz Maestro e ARTIFEX](docs/15_MIGRACAO_MAESTRO.md), o [plano de implantação](docs/13_ROADMAP_E_TAREFAS.md) e o [teste de produção](docs/12_TESTES_ACEITE.md).

## Desenvolvimento no Windows

Use PowerShell 7, Node/npm e Python 3.11+. Para preparar uma instalação local, `npm --prefix apps/web ci` instala as dependências do frontend e `python -m pip install -r services/api/requirements-dev.txt` prepara a API e os testes. Os testes de navegador usam o Microsoft Edge já instalado.

```powershell
.\scripts\dev_start.ps1
```

A conversa pode ser ativada pelo host com `.\scripts\dev_start.ps1 -EnableCodex`. A API usa a sessão ChatGPT do Codex instalado. Cada clique em **Enviar ao Codex** pode consumir a cota da conta. O painel mostra a conexão do Codex e a disponibilidade dos motores em campos distintos.

Para gerar, use o iniciador do ComfyUI dedicado na porta `8196` e passe a raiz ao ARTIFEX com `.\scripts\dev_start.ps1 -EnableCodex -ComfyRoot '<raiz do ComfyUI do ARTIFEX>'`. O worker usa a mesma raiz de dados da API. O catálogo verifica a instalação dedicada antes de oferecer o perfil H3 Image de 2560 × 1440.

Acrescente `-EnableCinema` para iniciar o H3 de vídeo na porta `8197` com as dependências H3 qualificadas da mesma raiz. A opção `-ComfyVideoPort` permite usar outra porta dedicada. A fila local admite uma geração por vez conforme o estado da GPU e das instâncias do ARTIFEX.

Os dados ficam em `storage/data` por padrão. Use `-DataRoot` ao iniciar para escolher uma raiz separada. A aplicação cria seu próprio `artifex.sqlite` e grava as mídias e os backups dentro da raiz. A importação de áudio e vídeo usa FFmpeg e ffprobe instalados no `PATH`.

A Home usa `http://127.0.0.1:5173` e a API usa `http://127.0.0.1:8000`. Caso essas portas estejam ocupadas, passe outro par, por exemplo `-ApiPort 8016 -WebPort 5178`. O script verifica os serviços antes de anunciar que a sessão está pronta. Os logs ficam em `storage/dev/`.

Para encerrar a sessão gerenciada, execute `.\scripts\dev_stop.ps1`. O script confere a identidade de cada processo registrado no início da sessão. Reinicie a sessão para recarregar código Python. O frontend atualiza durante o desenvolvimento.

## Verificação

```powershell
npm run lint
npm run typecheck
npm run build
npm test
python -m ruff check services/api tests
python scripts/validar_blueprint.py
python scripts/consolidar_documentacao.py --check
```

Com a sessão de desenvolvimento ativa, use as portas efetivas ao executar os testes da Home.

```powershell
$env:ARTIFEX_HOME_TEST_PORT = '5173'
npm run test:home
```

Com a sessão habilitada e autenticada, defina `ARTIFEX_EXPECT_CODEX=1` para exigir prontidão do App Server no teste da Home. Os testes de envio e cancelamento usam fixtures locais.

`npm run test:workspace` executa a jornada de criação, edição, upload e backup no Edge. Defina `ARTIFEX_WORKSPACE_TEST_PORT` com a porta da sessão iniciada com `-DataRoot` em uma raiz isolada para os registros de teste.

## Documentação

- [Produto e escopo](docs/01_PRODUTO_E_ESCOPO.md)
- [Arquitetura](docs/02_ARQUITETURA.md)
- [Experiência e design](docs/03_UX_E_DESIGN_SYSTEM.md)
- [Codex, MCP e ComfyUI](docs/09_CODEX_MCP.md)
- [Testes de aceite](docs/12_TESTES_ACEITE.md)
- [Integrações da comunidade e montagem de exemplo](evidence/comunidade_integrada.md)
- [Progresso e evidências](evidence/progresso.md)
- [Documentação unificada](DOCUMENTACAO_UNIFICADA.md)

`docs/`, `contracts/` e `AGENTS.md` documentam o fluxo vigente. O kit original e seus checksums registram a especificação recebida.

---

## Fonte [AGENTS.md](AGENTS.md)

# Instruções permanentes de engenharia do ARTIFEX

## Distribuição web — ordem do proprietário, 2026-11-25

O ARTIFEX é acessado pelo navegador em `https://artifex.pemaratech.com.br`. API, worker e RTX 5090 permanecem no computador de produção. O gateway usa o login, as contas e a validação de sessão do Maestro. O escopo público termina no gateway autenticado. [Operação web](docs/17_WEB_DOMINIO.md)

## Pedidos ao Codex e continuação de filmes — ordem do proprietário, 2026-11-24

Todo pedido em linguagem natural de criação, continuação e edição no ARTIFEX chega ao Codex via App Server. O Codex coordena as ferramentas do ARTIFEX via MCP e encaminha a geração qualificada ao ComfyUI pelo domínio e worker. A aba **Continuação e edição** leva ao Codex o contexto do projeto, da montagem e das mídias selecionadas. O Codex executa o pedido no projeto em revisões recuperáveis e usa o ComfyUI quando a continuação precisa de material novo. O app controla as autorizações para operações com impacto e lê o estado dos jobs e da timeline no backend. Esta ordem atualiza os trechos anteriores que tratavam o Codex como opcional nos pedidos. A integração e os limites estão em `docs/09_CODEX_MCP.md`.

1. **Identidade e escopo:** ARTIFEX = produto NOVO. Não criar “Maestro 5.0”. Só reusar componentes legados via adapters auditados, em runtime isolado.
2. **Usuário primeiro:** modo Simples sempre padrão, controle Avançado recolhido; o botão deve fazer algo real ou estar claramente desativado.
3. **Fonte da verdade:** `docs/`, `contracts/`, `references/open_source_lock.json`; contratos e evidências antes de integrar código de terceiros.
4. **Pilares:** Cinema, Imago, Sonus, Musica, Forma, Projetos, Codex; backend separa Media, Project, Generation, ModelCapability, Asset, Timeline, Voice, Agent.
5. **Autoridade:** usuário aprova despesas, downloads, publicação, exclusão, clonagem de voz, alterações destrutivas e render de alta VRAM; Codex só propõe/solicita por API autorizada.
6. **Arquitetura:** UI React/TS no navegador; gateway web autenticado; API FastAPI em loopback; worker independente; modelo/ComfyUI separado; operações privilegiadas decididas pela API.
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

## Responsabilidade de engenharia

Codex implementa, consolida e testa na sessão principal. O usuário dirige o produto e aprova as produções. O protocolo é Codex App Server + MCP ARTIFEX. O planejamento vigente está em `docs/13_ROADMAP_E_TAREFAS.md`.

## Continuidade fotográfica em produções com múltiplos takes

No Maestro e no ARTIFEX, use a skill pemara-continuidade-de-luz e a função de revisão do agente de continuidade. Registre o quadro-mestre escolhido para o cenário antes de gerar as âncoras e confira ambas contra a mesma referência. Calibre cada novo ângulo nos mesmos materiais, documente as fontes e seus efeitos previstos, preserve a versão de luz no pedido e confira o vídeo completo. O recibo de geração deve identificar as referências realmente ligadas ao modelo. Preserve a aprovação humana.

---

## Fonte [docs/01_PRODUTO_E_ESCOPO.md](docs/01_PRODUTO_E_ESCOPO.md)

# 01 — Visão de produto, UX e escopo

## Proposta

PEMARA ARTIFEX é uma plataforma de produção criativa local-first. O usuário descreve em suas palavras o vídeo, a imagem ou o áudio que quer criar. O Codex recebe o pedido com o contexto do projeto e coordena as ferramentas que produzem e salvam o resultado. Cinema, Imago, Sonus e Musica têm telas próprias. Parâmetros técnicos ficam em **Avançado**. Qualquer resultado pode se tornar referência, take, personagem, elemento de timeline ou versão derivada.

## Público

- Iniciante: nenhum conceito de checkpoint/steps/CFG/node é necessário.
- Criador intermediário: presets cinematográficos e estilos, referências, perfis e retakes.
- Avançado: motor específico, LoRAs compatíveis, força, seed, steps, VAE/workflow qualificados, relatórios e export.

## Navegação principal

- **Início:** Cinema, Imago, Sonus e Musica, conversa recolhida e projetos recentes. A Galeria avulsa guarda criações feitas sem projeto.
- **Projetos:** busca, abrir, duplicar e arquivar. Cada projeto reúne episódios, cenas, takes, personagens, mídia, montagem e a aba **Continuação e edição**.
- **Biblioteca:** imagens, vídeos, músicas, áudios, referências, versões, filtros, tags, proveniência.
- **Modelos:** instalado/compatível/offline, família, capacidades e espaço; instalação só com permissão.
- **Perfis:** estilo visual, cinematografia, movimento, identidade, acabamento, LoRAs.
- **Recursos:** filas, GPU, histórico técnico, suporte e diagnóstico; sem métricas invadindo a Home.
- **Codex:** conversa na Home e na aba Continuação e edição, com contexto de projeto, cena, take ou montagem.

## Funcionalidades do MVP 1 (obrigatórias)

1. Criar/abrir/renomear projeto e preservar estado no disco.
2. Nova criação pelos quatro módulos com parâmetros claros e validação por capacidades.
3. Biblioteca de assets e referências com thumbnails, hash, versões, tags e origem.
4. Um adaptador ComfyUI (sem modificar runtime) para geração de imagem e/ou vídeo quando qualificado; simulação só em fixture de teste, explicitamente marcada.
5. Som: pelo menos um adaptador de transcrição/voz ou efeito local após qualificação; placeholder sem ação falsa antes disso.
6. Visualizador, comparação lado a lado, aprovar/rejeitar, enviar mídia à timeline.
7. Timeline com vídeo/voz/música/SFX e exportação confiável via FFmpeg, começando simples.
8. Encaminhar pedidos em linguagem natural ao Codex via App Server. Usar MCP ARTIFEX para consultar contexto, preparar geração e executar edições autorizadas em revisões da timeline.
9. Catálogo de perfis e LoRAs com compatibilidade baseada em dados, não em heurística apenas nominal.
10. Modo Simples/Avançado e estados honestos (indisponível, instalável, bloqueado, pronto).

## Depois do MVP (não bloquear a primeira versão)

- Planejamento de câmera 3D por cena com prévia de enquadramento, entregue na [Fase 11](evidence/fase_11.md). A aplicação de uma trajetória física à geração depende da qualificação do motor.
- Motion transfer sofisticado, reconstrução 3D, retake por máscara temporal, treinamentos de LoRA, cloud, múltiplos usuários, colaboração em rede, HDR, masterização complexa e escalonamento multi-GPU. Começar pelos contratos e interfaces dessas capacidades.

## Fora de escopo expresso na Fase 00

- Render real, instalação de pesos, migração de banco Maestro, auto-edição do Codex, publicação web pública, billing e assinatura, troca de senha do Maestro, controle de processos desconhecidos.

## Objetivos de aceitação

- Usuário inicia nova criação descrevendo o pedido em um único campo. O Codex solicita dados adicionais quando forem necessários para executar.
- Abre um projeto e encontra os mesmos takes e configurações ao reiniciar.
- Tarefas com falha mostram erro/como corrigir; não retornam "sucesso" com vídeo inexistente.
- Alterações não destrutivas mantêm original.
- Qualidade e durações são apenas ofertas quando suportadas por engine e orçamento da GPU.

---

## Fonte [docs/02_ARQUITETURA.md](docs/02_ARQUITETURA.md)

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

Na sessão de desenvolvimento a UI React usa o proxy local para a API FastAPI. No domínio Pemara, o gateway serve o build React e encaminha as rotas da API pela sessão autorizada. O worker e os dados do ARTIFEX têm ciclo de vida próprio. [ARTIFEX web no domínio](docs/17_WEB_DOMINIO.md)

## Organização recomendada do API

`api/routes/{projects,assets,jobs,engines,profiles,characters,timeline,audio,agent}.py`, `domain/{models,errors,services}`, `adapters/{comfy,ffmpeg,audio}`, `persistence/{db,migrations,repositories}`. Separar domínio de HTTP e de runtime.

---

## Fonte [docs/03_UX_E_DESIGN_SYSTEM.md](docs/03_UX_E_DESIGN_SYSTEM.md)

# 03 — UX, identidade visual e telas

## Direção de arte aprovada

**Azul-marinho, laranja neon e branco.** A segunda prévia do pacote fornece a direção visual. A composição atual prioriza quatro entradas na Home, conversa recolhida e projetos recentes.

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
- Quatro cartões com ações distintas: Cinema, Imago, Sonus e Musica.
- Abaixo: Projetos recentes (miniaturas clicáveis, nome, categoria, data, número real de cenas). Estado vazio com ação “Criar projeto”.
- Cada cartão abre a ferramenta escolhida. A conversa geral fica em **Conversar com o Codex**. Em criações avulsas, a galeria é o destino inicial.
- Status GPU/fila discreto em Recursos; não abrir painel de métricas ao iniciar.

## Caminho iniciante: vídeo

**Cinema → pedido, modo e tipo de produção → Gerar vídeo.** Referências aparecem nos modos que as usam. **Opções de vídeo** reúne o motor e os ajustes de direção e saída. Na mesma tela, assista aos vídeos em **Resultados** e prepare o próximo take com **Continuar do último quadro** ou **Usar quadro exibido**.

Campos: `styleProfileId`, `durationSeconds`, `aspectRatio`, `qualityTier`, `engineId`, `referenceAssetIds`, `projectId`. Mostrar duração máxima por take, diferença entre duração total da sequência e capacidade nativa; 30/60 s pode exigir múltiplos takes. Não oferecer opção impossível sem explicação.

## Caminho iniciante: foto

**Imago → gerador, perfil, orientação e resolução → Gerar imagem.** Na área de resultado, o usuário pode comparar com a fonte e reutilizar a imagem como referência de personagem ou cenário.

## Caminho iniciante: áudio

Em **Musica**, escolha motor, perfil e vocal ou instrumental. Em **Sonus**, escolha narração ou conversão de voz. A autorização para usar a referência acompanha o pedido.

## Tela projeto

- Header: nome, tipo, formato, status, botão Nova cena/take.
- As abas do projeto são Estrutura, Cinema, Continuação e edição, Gerações e Histórico e backup. A mídia do projeto abre na Biblioteca.
- Scene board: cartões com ordem, estado, referência, duração, previews e variantes por take.
- Viewer: fonte, vídeo, play/pause, scrub, marcação com frame/timecode, comparar 2–4 versões, aprovar/rejeitar (motivo), pedir correção ao Codex.
- Em **Continuação e edição**, conversa e timeline compartilham o projeto aberto, a versão de montagem e a seleção atual. Pedidos de edição aplicados criam outra revisão para prévia. As faixas de vídeo, voz, música e efeitos também têm controles manuais.

## Elementos de acessibilidade

- Teclado com tab/foco visível; botões com rótulos; contraste AA; `prefers-reduced-motion`; tooltips informativos mas não obrigatórios.
- Erros e campos têm rótulos reais; não codificar estado só por cor. Idioma padrão pt-BR.
- Informar quando operações demandam downloads, custo, grande VRAM, saída cloud e permissão de voz.

## Evitar

Dashboards de sensores no home, cinco versões da mesma ação, paleta decorativa, múltiplos efeitos glow, controles ilegíveis sobre imagens, janelas popup em cascata, codinomes técnicos como opções principais, ícones com semântica inconsistente, credenciais no frontend.

## Entrega da Fase 01

Capturas verificáveis em 1440x900 e 390x844, vídeo/foto/áudio alternando o painel, criação sem modelo pronto mostra estado indisponível honesto, layout sem scroll horizontal e aprovação visual baseada na imagem de referência.

---

## Fonte [docs/04_API_E_CONTRATOS.md](docs/04_API_E_CONTRATOS.md)

# 04 — API REST v1 e contratos tipados

## Mídia da galeria e quadro de partida

| Ação | Requisição JSON local | Resposta |
| --- | --- | --- |
| Copiar criação avulsa | `POST /v1/assets/{id}/copy-to-project` com `projectId` e `requestId` | 201 e Asset do destino. O original conserva ID e SHA-256. |
| Preparar âncora | `POST /v1/assets/{id}/frames` com `frame` inteiro a partir de zero e `requestId` | 201 e Asset PNG no projeto do vídeo. O índice se refere ao quadro decodificado. |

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

Em `PATCH /v1/projects/{id}/scenes/{sceneId}`, `cameraPlan` salva a abertura e o encerramento do plano em uma revisão da cena. Cada posição define o ângulo horizontal, a elevação, a distância, a lente e a altura do ponto de mira. O detalhe do projeto devolve o plano junto da cena, com valor nulo em cenas sem plano. Os ZIPs anteriores continuam restauráveis. [Contrato de câmera](contracts/camera-plan.schema.json)

Em `PATCH /v1/projects/{id}`, `archived: true` grava e verifica o pacote do projeto antes de remover os arquivos ativos. `archived: false` valida o pacote e restaura os arquivos. `archivedOnDisk` sinaliza que o projeto está no G:. `storageOperation` indica uma operação iniciada que ainda pode ser concluída. A exclusão exige o nome exato e retorna `{ "projectId": "…", "deleted": true }`. Gerações e exportações em andamento bloqueiam as operações de armazenamento com `PROJECT_WORK_ACTIVE`.

Listas de projetos e mídia usam `limit` e `cursor`. O histórico usa `beforeRevision`. O detalhe do projeto contém `project`, `episodes`, `scenes` e `takes`. A biblioteca entrega [metadados públicos do asset](contracts/asset.schema.json), incluindo `previewUrl` e `thumbnailUrl` quando disponíveis.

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

Na integração do controle de Cinema, o job passa por `VERIFYING` após cada geração e associa o relatório ao hash do candidato. A nova tentativa usa o pedido original, o hash recusado e o número da tentativa como chave de deduplicação. O adaptador grava o pedido de correção antes de consultar ou enviar outro job ao runtime. Um pedido pendente usa o estado observado da fila. Uma revisão esgotada retorna `FAILED` com a causa técnica. Só `review_ready` registra o MP4 composto em `artifactIds` e avança o job para `COMPLETED`. [Regras de revisão do plano](docs/07_CINEMA_E_CONTINUIDADE.md#controle-automático-antes-da-prévia)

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

---

## Fonte [docs/05_DADOS_E_PROJETOS.md](docs/05_DADOS_E_PROJETOS.md)

# 05 — Dados, estrutura de projeto e versionamento

## Origem de uma derivação

A galeria interna e os projetos têm bibliotecas separadas. Uma cópia da galeria recebe ID do destino e conserva os bytes e o hash do original. O registro de origem guarda `sourceAssetId` e `sourceSha256`. Um quadro extraído guarda também `frame`. A geração seguinte faz referência ao PNG por ID. As versões e as decisões humanas pertencem ao take. O link `#projetos/{projectId}/cena/{sceneId}` reabre a cena salva.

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
{ARTIFEX_DATA_ROOT}/
  artifex.sqlite
  projects/{projectId}/
    project.json                  # manifesto exportável, não fonte exclusiva de verdade
    assets/{assetId}/source.ext
    assets/{assetId}/thumbnail.webp
    episodes/{episodeId}/scenes/{sceneId}/takes/{takeId}/
    exports/
  staging/uploads/{uploadId}/
  staging/backups/{temporaryId}/
  recovery/uploads/
  cache/                          # descartável
  logs/                           # retenção limitada, redigidos
  backups/                        # cópia íntegra gerenciada
```

Paths de assets gravados em disco são relativos ao `DATA_ROOT` configurado e validados com `resolve()`. Não seguir symlinks fora da raiz; criar staging e mover atomicamente. A biblioteca usa IDs e manifestos, não basename do arquivo original.

Na Fase 02, `ARTIFEX_DATA_ROOT` aponta para `storage/data` por padrão. A mídia original e a miniatura são publicadas juntas em uma pasta por asset. A API registra o SHA-256 dos bytes originais e mantém o nome enviado como metadado. Se um encerramento interromper a confirmação no SQLite, a próxima inicialização move as pastas importadas sem registro para `recovery/uploads`.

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

As migrações 1 e 2 preparam e versionam o banco próprio do ARTIFEX. A revisão do projeto cobre alterações na estrutura e importações. O histórico usa `audit_events` e guarda o antes e o depois dos campos editados e a mudança de posição quando aplicável. O identificador de aplicação do SQLite protege contra a abertura de bancos alheios com o mesmo nome.

A migração 4 guarda os estados completos da montagem em `timeline_revisions`, vinculados ao mesmo projeto. Os clipes guardam `assetId`, posição, início e fim exclusivo em quadros da montagem. Uma revisão recuperada volta como nova revisão. As versões de take preservam a mídia e os parâmetros associados ao recibo. Aprovações e marcadores exigem o SHA-256 exato. O backup inclui personagens, versões, marcações e revisões da montagem junto aos originais.

## Backup/export

Exportar projeto como manifesto + mídia + checksums, sem copiar pesos. Restore com verificação de hash, sem modificar projeto existente (importar como ID novo ou merge explícito). Validar espaço disponível antes de iniciar.

**Criar backup local** publica `backups/{backupId}/manifest.json` junto dos originais copiados após conferir tamanho e SHA-256. O manifesto inclui estrutura, revisão, histórico e caminhos relativos dos arquivos copiados. Cada operação cria seu próprio diretório.

## Arquivar, restaurar e apagar projetos

**Arquivar no G:** publica `G:/Projetos_Arquivados/ARTIFEX/{projectId}.zip` com o catálogo do projeto, mídias, exportações, backups e arquivos de geração identificados pelo ARTIFEX. O manifesto registra tamanho, SHA-256 e data de modificação dos arquivos. A API relê o ZIP antes de remover os arquivos ativos. O catálogo SQLite conserva a entrada para a aba **Arquivados** e guarda a etapa da operação para retomar em caso de interrupção. `ARTIFEX_ARCHIVE_ROOT` permite definir uma raiz isolada para testes.

**Restaurar** confere o ZIP e devolve os arquivos aos caminhos do projeto, mantendo o mesmo identificador. O pacote é removido depois que os arquivos ativos voltam. Projetos arquivados apenas no catálogo podem ser movidos ao G: pela aba **Arquivados**.

**Apagar** exige a digitação do nome do projeto. A operação remove os arquivos e registros sob gestão do ARTIFEX, inclusive backups locais e o pacote arquivado. O recibo técnico de repetição conserva apenas o identificador. As operações bloqueiam enquanto há geração ou exportação do projeto em andamento.

---

## Fonte [docs/06_MOTORES_PERFIS_LORAS.md](docs/06_MOTORES_PERFIS_LORAS.md)

# 06 — Motores, capacidades, estilos, perfis e LoRAs

## Oferta na sessão de criação

| Família | Controles oferecidos pela receita | Entrega |
| --- | --- | --- |
| H3 Image e Qwen-Image 2.1 | Texto, referência, avatar e pessoa quando o runtime declara as entradas necessárias | PNG 720p, 1080p, 2K ou 4K em horizontal ou vertical |
| Qwen + Fix e HiDream-O1 | Texto para imagem | Mesmas opções de entrega, matriz nativa indicada na tela |
| H3 Base e Pika Flex | Texto, primeira âncora, duas âncoras ou referência | Draft, Production, Hero e Master. 124 quadros a 24 fps |
| FastH3 V2 e Omni | V2 por texto. Omni por uma a três referências | Perfil e orientação explícitos |
| H3 com guia | Duas âncoras e quadro intermediário de câmera fixa | Fluxo especializado de continuidade |

Fonte de disponibilidade: API de motores e `/v1/cinema/options`. O teste por máquina, motor e modo está na [matriz de paridade](docs/15_MIGRACAO_MAESTRO.md). Um estilo ou uma indicação de câmera altera o texto enviado ao modelo. A prévia ilustrativa de câmera mostra a direção solicitada.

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

Na Fase 03, o catálogo qualifica o perfil `h3_image_2560_v1` para texto em imagem no ComfyUI dedicado 0.45.0. A proporção suportada é 16:9, com 2560 × 1440 nativos. O grafo usa seis passos Euler com scheduler simple e CFG 1. A validação verifica os sete nós e os três pesos instalados. O perfil mantém a saída nativa. A indexação de LoRAs lê arquivos safetensors da pasta dedicada e registra hash, família e revisão quando presentes. A aplicação mantém a seleção de LoRA bloqueada neste perfil. [Guia oficial do H3 Image](https://docs.comfy.org/tutorials/image/minimax/minimax-h3-image)

Medições fixadas por motor/VRAM, imagem referência e seed. Testar throughput, estabilidade, consistência e qualidade humana. Diferenciar velocidade vs qualidade. Perfis só passam de `experimental` para `available` com recibo e revisão.


## Perfis de texto em imagem do Imago

O catálogo verifica o ComfyUI dedicado, os nós, as opções do sampler, os pesos e o worker. Cada pedido autorizado vincula projeto, motor, orientação e perfil. O H3 preserva o perfil legado `h3_image_2560_v1`. O Qwen-Image 2.1 usa o denoiser INT8 ConvRot, o encoder Qwen3-VL 8B e o VAE BF16 da revisão `5dc5850eb514a3685f6a03a2641728a8f7549c69`. São 40 passos Euler/simple no Qwen e seis no H3. A admissão reserva 22 GiB de VRAM para o Qwen e 28 GiB para o H3. Os dois exigem 32 GiB de RAM disponível.

O perfil expõe as dimensões nativas e as de entrega. A classificação 2K do seletor significa QHD (2560 × 1440) e 4K significa UHD (3840 × 2160). As dimensões são invertidas na vertical. A imagem parcial vem do sampler pelo WebSocket local e é identificada por tentativa e nó. O progresso chega a 100% quando o worker confirma a saída. Cancelamento, falha e nova tentativa encerram a exibição da miniatura transitória.

---

## Fonte [docs/07_CINEMA_E_CONTINUIDADE.md](docs/07_CINEMA_E_CONTINUIDADE.md)

# 07 — Cinema, direção, takes e continuidade

## Produção dentro da cena

Em Estrutura, selecione uma cena para abrir elenco, takes e versões já filtrados. Pela ficha do personagem, use uma referência como primeiro quadro. Registre o vídeo do projeto como versão do take. O comparador usa dois players e posição sincronizada. Para H3 Base com uma âncora, o comando de variação reaproveita a referência. Em **Continuar deste quadro**, informe o índice, veja o PNG extraído e abra o Cinema. O recebimento ou a verificação técnica de um take mantém a revisão artística pendente. A aprovação vincula a decisão ao SHA-256 da versão. A montagem aceita a versão aprovada.

## Cinema e Imago avulsos na Home

Cinema e Imago abrem em telas próprias. No Cinema, modos e perfis vêm de `/v1/cinema/options`. H3 Base e Pika oferecem texto, primeiro quadro, primeiro e último quadros e referência. Omni usa imagens de referência. FastH3 V2 usa texto. A galeria conserva as criações avulsas.

Os pedidos passam pelo Codex App Server com o perfil autorizado. Para preservar as chaves de mídia e a fila existentes, o backend mantém uma coleção interna de criações avulsas fora da lista de projetos. A primeira geração cria a coleção de forma idempotente. As âncoras também estão disponíveis diretamente no Cinema avulso.

## Gerar, assistir e continuar no Cinema

Escreva o pedido, confira o destino em **Salvar em**, declare o tipo de produção e clique em **Gerar vídeo**. **Resultados** acompanha a fila e mostra os vídeos do destino escolhido. Em telas estreitas, **Ver resultados** leva até a lista na mesma página. Motor, direção da câmera, qualidade e orientação ficam em **Opções de vídeo**.

Em um vídeo concluído, use **Continuar do último quadro**. Para outro ponto, pause ou avance o player e use **Usar quadro exibido**. O quadro entra como **Âncora inicial** no pedido do próximo take. O Cinema mantém o motor selecionado quando ele aceita a âncora. Quando a entrada é incompatível, o seletor **Motor para continuar** mostra as opções disponíveis. O próximo render começa quando você confirma **Gerar vídeo**. [Referência de fluxo do Google Flow](https://support.google.com/flow/answer/16935718)

Para conferir a passagem entre takes, use **Adicionar à sequência** nos resultados que quer assistir. Em **Prévia da sequência**, as setas mudam a ordem e **Reproduzir sequência** toca os clipes em ordem no mesmo player. O rascunho é mantido na aba ao recarregar, com uma ordem por destino. A prévia usa os arquivos existentes. Para salvar e exportar uma montagem do projeto, use **Continuação e edição**.

## Jornada

`Projeto → Episódio → Roteiro → Personagens/Cenários → Cenas → Storyboard → Takes → Revisões → Montagem → Exportação`.

**Na Home:** clicar Cinema abre criação rápida. **Dentro do projeto:** clicar Nova cena ou Novo take. Não obrigar usuário a preencher bíblia inteira para fazer vídeo avulso; oferecer continuação guiada quando projeto cresce.

## Continuação e edição

O usuário abre a montagem no projeto e pede a mudança ao Codex em linguagem natural. A conversa recebe a revisão da timeline, a cena ou o trecho selecionado e as versões de takes que estão na montagem. O Codex aplica cortes, ordem ou ajustes nas faixas por ferramentas tipadas e apresenta a revisão criada para prévia. Quando faltar um take para continuar a cena, o fluxo consulta as referências aprovadas e envia a geração ao ComfyUI pela fila do ARTIFEX, conforme a autorização do pedido. O retorno fica vinculado ao take e ao pedido que o originou.

## Corrigir mancha no fundo

A análise começa quando um vídeo entra na montagem ou quando uma montagem ativa com vídeos existentes é aberta. O worker usa os próprios quadros do take e, quando disponíveis, as referências já vinculadas à origem. O alinhamento acompanha translação, rotação e variação de escala. A máscara depende da concordância entre as referências e da visibilidade do fundo. A correção usa o brilho dessa região em quadros sucessivos. [Rastreamento e alinhamento](https://docs.opencv.org/4.x/dc/d6b/group__video__track.html)

O compositor trabalha com a geometria e a cadência nativas de MP4 H.264 progressivo de 8 bits, com cadência constante, dimensões pares e timecode que o worker consegue preservar. A duração sai da fonte. O worker usa FFmpeg e NVENC na sessão Windows, copia as faixas de áudio e verifica tempo, geometria e hashes antes de registrar cada mídia.

Uma correção verificada entra automaticamente em uma nova revisão recuperável. **Continuação e edição → Corrigir mancha no fundo** abre o original e o resultado. A revisão guarda as posições e os pontos de entrada e saída dos clipes. A versão automática de um take vinculado fica pendente de revisão humana. Em regiões sem evidência suficiente, o job registra o resultado da análise e a montagem conserva a fonte. Restaurações de revisão são respeitadas pelo worker. [Regressão do fluxo automático](services/api/tests/test_automatic_background.py)

**Avançado · correção manual** continua disponível para comparar candidatos anteriores do perfil de câmera fixa em 1088 × 608. [Fluxo manual](services/api/tests/test_background_repair.py)

## Cena e take

- Cena: objetivo dramático, ação em continuidade, local, horário, estilo e elenco.
- Take: uma proposta com prompt, duração nativa, motor, referências, enquadramento, plano de movimento, seed, parâmetros e LoRAs.
- Versões: take_01_v01, v02..., cada arquivo com hash e metadados imutáveis; novo arquivo não substitui aprovado.
- Rejeitar/Refazer: botão “Refazer este take” com diferenças solicitadas; mudanças seletivas preservam referências originais.
- Comparar: 2 takes lado a lado sincronizados por timecode, zoom, marcador de defeitos.
- Reusar: “Usar último quadro como referência” quando o motor oferece suporte; armazenar resultado e contrato de continuidade.

## Direção de câmera e estilo

Em **Estrutura → Câmera 3D**, salve os enquadramentos e clique em **Abrir plano no Cinema**. O Cinema preenche o projeto, o pedido com a direção da cena e a orientação inicial. Em **Opções de vídeo → Direção textual de câmera**, o plano salvo vem selecionado e você pode conferir os valores de abertura e encerramento que acompanharão o pedido ao Codex. Escolha **Livre** para retirar a direção ou outro movimento do catálogo. O plano fica disponível quando o destino é o projeto de origem e o modo usa direção textual.

Para o **Zoom do plano salvo**, mantenha ângulo, elevação, distância e ponto de mira iguais na abertura e no encerramento. Ajuste a distância focal final para 1,25 vezes a inicial, por exemplo 40 mm e 50 mm. Salve, abra o plano no Cinema e selecione **Animar uma âncora**, **Animação**, **MiniMax H3 Base**, **Draft** e **Horizontal**. Escolha a imagem inicial e abra **Enquadramento final → Zoom do plano salvo** para conferir as guias.

O Cinema usa a âncora para a abertura e um recorte central para o encerramento. O H3 gera o movimento entre as guias. A fila valida o plano salvo da cena e guarda a cópia usada no pedido. O recibo reúne o plano, o SHA-256 da âncora e as coordenadas do recorte final. Se o plano mudar antes da admissão, reabra a cena no Cinema.

No Cinema, selecione **MiniMax H3 Base → Animar uma âncora → Enquadramento final → Zoom central de 1,25×**. As duas prévias mostram a abertura e o recorte solicitado para o encerramento. O worker adapta a imagem ao quadro de saída com `ImageScale`, calcula um recorte central com `ImageCropV2` e liga as duas imagens às entradas `first_frame` e `last_frame` do H3. O modelo gera a transição. Este perfil controla o enquadramento pelas extremidades. Trajetórias 3D, paralaxe e distância focal em milímetros continuam fora do escopo qualificado. [Teste de geração e medição](evidence/cinema_zoom_central.md)

Modelo sem API de câmera 3D controlável? Exibir “Direção textual de câmera” em vez de simular controle mecânico. Quando um node de depth/pose/3D existe e está qualificado, habilitar botão “Controle estrutural”. Assuntos repetidos e física são hipóteses generativas, não garantias do modelo.

## Continuação com câmera fixa

Use este modo quando a câmera e a luz do cenário permanecem fixas e a ação está limitada a uma área. O quadro de abertura define a geometria e os elementos protegidos. O quadro final indica a pose desejada. A máscara revisada cobre o deslocamento completo da personagem, incluindo cabelo, oclusões e sombras móveis. Na escala do quadro de abertura, preto conserva o cenário, branco recebe a imagem do H3 e cinza suaviza a borda.

1. Alinhe as duas âncoras no mesmo enquadramento. Se o movimento ocupar uma área pequena, use o mesmo recorte nas duas âncoras e gere essa região com mais pixels no H3 FL2VA. O recorte precisa conter a área móvel inteira e manter suas proporções. Preserve as referências de identidade que deram origem às âncoras.
2. O worker usa `compose_locked_take` para recolocar a região com Lanczos e compor cada quadro sobre a abertura. Nos pixels com máscara zero, a composição usa somente o quadro de abertura. A exportação usa NVENC, verifica a duração pelo timecode de todos os quadros e copia as faixas de áudio presentes. O arquivo novo tem recibo próprio, com hashes do take H3, do cenário, da máscara e do resultado.
3. Na integração com o job de geração, o worker recebe os ativos por ID no mesmo projeto e grava o MP4 composto como nova versão do take. A revisão humana confere rosto, pele e bordas da máscara principalmente durante o movimento. O mesmo modo requer outro enquadramento ou outro tratamento quando a ação atravessa uma região que precisava ficar fixa.

O compositor local foi validado com um plano live action da ceramista. A aba Vídeo aciona o modo de câmera fixa pela fila local, com duas imagens alinhadas do mesmo projeto. [Implementação do worker](services/worker/cinema_continuity.py) · [Evidência da integração](evidence/h3_video_cinema_integrado_20261124.md)

### Controle automático antes da prévia

O plano deriva a região da ação, a máscara e amostras de fundo a partir dos quadros aprovados. O worker chama `finish_h3_take` após a geração e examina o vídeo composto quadro a quadro. O perfil de câmera fixa gera vídeo mudo a 24 fps e aceita para revisão um take do projeto em MP4 H.264, com até 124 quadros, 1088 × 608 e esse mesmo FPS.

- **Pausa acima de um segundo.** A primeira medição procura quase imobilidade. Uma segunda medição, em partes da região de ação e janelas de meio segundo, distingue deslocamento lento e progressivo de congelamento. O worker preserva o movimento lento e marca os intervalos inconclusivos. Em um take mudo com emenda segura, encurta a pausa confirmada para cerca de meio segundo e verifica o arquivo exportado. Um take inteiramente parado, uma emenda visível ou um corte que afetaria a faixa original pede nova geração.
- **Ritmo escolhido no pedido.** A ação contínua é o padrão. Em **Avançado → Ritmo da cena**, é possível pedir que pausas planejadas sejam preservadas. O worker continua conferindo a luz, a cor e a sobreposição de poses e registra as pausas preservadas.
- **Luz ou cor fora da referência.** O worker compara a luminosidade e a cor de cada amostra com a abertura. Um desvio sustentado e consistente recusa o candidato. Se a estrutura da amostra variar durante o desvio, o intervalo recebe uma marca de incerteza. O pedido ao H3 descreve em linguagem natural a região afetada, inclusive quando surge uma claridade localizada em uma área mais escura que a referência. O recibo guarda a medida, a caixa e os quadros da amostra.
- **Sobreposição de poses.** A conferência procura um intervalo sustentado parecido com a fusão entre as poses de abertura e de encerramento. A correção pede movimento físico contínuo com uma pose por quadro. Se a falha aparecer em uma versão encurtada, o worker traduz os intervalos para os tempos do take original antes de pedir o retake.
- **Fila de geração.** O adaptador grava o pedido de correção e enfileira até um retake quando o pedido original o autoriza. Reutiliza as referências e o perfil H3 de vídeo. O job aguarda em `WAITING_FOR_RESOURCES` quando o runtime está indisponível. A nova versão passa pelo mesmo controle. Se também falhar, o app mantém o diagnóstico e a correção proposta com a prévia retida. A saída que passa pelo controle fica disponível para revisão humana.

O corte, as amostras de cor e a comparação de poses são locais. A máscara acompanha o contorno da área que muda entre as âncoras. Julgamentos de direção sobre o sentido de uma pausa ou de uma mudança de iluminação seguem o contrato Gemini Decision 1 quando o uso de mídia estiver autorizado. [Worker de revisão](services/worker/cinema_review.py)

### Quadro intermediário e proteção do cenário

No vídeo de câmera fixa, **Avançado → Quadro intermediário (experimental)** aceita uma terceira imagem alinhada do mesmo projeto. A posição usa os quadros 1 a 122 de um take nativo de 124 quadros a 24 fps. Com a opção autorizada, o worker verifica o perfil H3 Ref2VA local e usa os nós nativos Add Guide para condicionar a abertura no quadro 0, a pose intermediária na posição indicada e o fim no quadro 123. Se o pedido traz um take existente, o Cinema o examina antes e usa o perfil guiado para a tentativa adicional autorizada caso o take seja recusado. [Perfil H3 do Cinema](services/api/app/generation/cinema_profile.py) · [Documentação H3 Multiframe](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-multiframe)

O worker identifica porções de fundo estável nas três referências e confere se elas permanecem visíveis em cada quadro. Nas porções que passam nessa checagem, recompõe os pixels usando a abertura. Porções ocluídas pela pessoa seguem a máscara da ação. A proteção é conservadora e depende de câmera fixa e fundo alinhado. O recibo guarda o hash da máscara de fundo, a cobertura observada e a posição do quadro-guia. O resultado composto passa pelo controle de ritmo, luz, cor e pose antes da revisão humana. A geração guiada também é recusada quando a geometria da região de ação diverge fortemente da abertura nos primeiros quadros. [Composição por quadro](services/worker/cinema_background.py) · [Controle da abertura](services/worker/cinema_review.py)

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

## Ensaio de movimento com duas pessoas

No Cinema, o perfil **MiniMax H3 Ref2VA · Coreografia** recebe quatro imagens distintas do mesmo destino. Preparação abre o take no quadro 0, recuperação encerra no 123 e o diretor marca os quadros intermediários de contato e separação. Use o mesmo enquadramento e a mesma orientação nas quatro imagens. O ARTIFEX encadeia quatro nós nativos MiniMaxH3AddGuide na ordem escolhida. O recibo registra as mídias, os tempos, o modelo, a seed e o hash do workflow.

**Preparar ensaio de movimento** estima os esqueletos dos dois intérpretes e interpola suas poses. Na revisão de cada versão, **Direção e análise do movimento** sincroniza o ensaio, o vídeo e as poses medidas. A análise usa a CPU local, amostra o vídeo a cada três quadros e permite investigar intervalos de extensão sustentada. O deslocamento horizontal é relativo à imagem e inclui o movimento da câmera. Oclusões, inversão de posição e desfoque podem comprometer a identificação dos atores. O marcador de adereço é manual. A decisão artística continua com o diretor.

Para habilitar a medição, configure no ambiente do servidor os pesos locais YOLOX L ONNX em ARTIFEX_PERSON_ONNX e DWPose 384 batch 5 TorchScript em ARTIFEX_POSE_TORCHSCRIPT e disponibilize OpenCV, NumPy, ONNX Runtime e PyTorch no Python da API. A falta dos pesos retorna indisponibilidade na revisão. O endpoint de revisão aceita imagens e vídeos MP4 de até 12 segundos, limitados a 300 quadros.
O operador também pode definir essas duas chaves com caminhos absolutos em motion-models.json na raiz de dados da sessão. As variáveis de ambiente têm precedência.

## Estado do take no Cinema

O Cinema registra a mídia depois de conferir o histórico do prompt e validar o arquivo do motor. Pode haver um intervalo entre a saída da fila do ComfyUI e a leitura do histórico. Nesse intervalo, o worker consulta novamente o mesmo prompt. A primeira ausência observada inicia uma janela de 120 segundos. Uma consulta que falha por perda de conexão mantém o pedido pendente de confirmação. O worker só registra execução incerta depois de voltar a consultar o motor e confirmar que o prompt continua ausente ao fim da janela.

## Enquadramento da exportação

Em **Projetos → Continuação e edição → Prévia e exportação da revisão**, o MP4 usa as dimensões da montagem. O exportador dimensiona cada clipe com Lanczos considerando a proporção de exibição. Para diferenças de até 1%, ele preenche o quadro e recorta o pequeno excedente de forma centralizada. Assim, um take H3 de 1088 × 608 ocupa todo o quadro Full HD. Quando as proporções diferem mais, o exportador mantém a imagem inteira e centraliza as barras no eixo necessário. A prévia da emenda usa a mesma regra de enquadramento.

O tipo de produção **Live action** ou **Mista** seleciona o codificador H.264 NVENC para a exportação. O recibo informa o codificador em `videoEncoder`. Uma nova exportação da mesma revisão recebe seu próprio arquivo e preserva a montagem e as exportações anteriores.

## Corte por oclusão

Na revisão atual de **Projetos → Continuação e edição**, escolha dois vídeos contíguos da mesma faixa no seletor **Par de takes**. **Sugerir corte** examina até dois segundos no final aparado de A e no início aparado de B. Por exemplo, uma coluna clara pode cobrir o primeiro plano pela direita e revelar o segundo no mesmo sentido.

O FFmpeg decodifica a sequência local com os tempos de apresentação da fonte. O OpenCV reduz cada quadro a uma grade de 12 × 8 regiões. O analisador mede quando faixas sucessivas passam a ter a cor da superfície que cobre a cena. Ele procura uma borda horizontal ou vertical que progrida por pelo menos três instantes e compara o sentido, a velocidade e a cor nos dois takes. Aceita até 240 quadros por janela. A cobertura exibida é a porcentagem estimada da grade próxima à cor de cobertura. O cálculo dispensa IA, rede e GPU.

A primeira versão favorece superfícies relativamente uniformes que ocupam ao menos 82% da imagem. Oclusões parciais, muito texturizadas, diagonais ou rápidas podem passar despercebidas. Um cenário com mudança semelhante também pode produzir uma sugestão indevida. Quando os sinais são incompatíveis, o painel mostra **Nenhuma oclusão compatível neste par**.

A prévia reproduz até um segundo de cada lado da emenda, incluindo o áudio e o volume desses dois clipes. Ela usa a grade de edição de 24 fps e exclui as faixas separadas de voz, música e efeitos. Ajuste **Último quadro de A** e **Primeiro quadro de B** para comparar. **Aplicar em nova revisão** apara A e B e posiciona B logo após A. Os demais clipes mantêm suas posições absolutas, o que pode abrir um intervalo depois de B. É possível restaurar a revisão anterior. A análise de fala, intenção narrativa e aprovação artística cabe ao editor.

## Montagem por sequência e filme inteiro

Em **Projetos → Continuação e edição → Montagem do filme**, escolha a revisão da montagem que contém uma sequência, dê um nome e clique em **Adicionar revisão ao filme**. Para começar outro trecho, use **Abrir montagem inicial para nova sequência**. O editor abre uma nova revisão de trabalho e preserva os cortes já guardados.

**Editar** abre uma cópia da revisão daquela sequência no editor. Depois do ajuste, **Usar revisão … em …** substitui só a versão escolhida daquela sequência no filme. **Subir** e **Descer** definem a ordem das sequências. Retirar uma sequência da lista preserva a revisão na montagem. Cada alteração cria uma revisão do filme. Pedidos de exportação já enviados usam a ordem e os cortes que estavam selecionados no envio.

Cada sequência comporta até 40 clipes e dez minutos a 24 fps. O filme aceita até 180 sequências, sujeitas ao espaço disponível. O piloto pelo domínio cobriu três sequências e 10 min 24 s. Escolha o tipo de produção e clique em **Exportar filme inteiro**. Live action e produção mista usam Lanczos e NVENC. As sequências seguem a geometria da montagem do projeto. O som de cada trecho é mixado em estéreo a 48 kHz. Trechos mudos recebem silêncio da duração correspondente.

**Interromper exportação do filme** guarda as sequências concluídas. **Retomar exportação do filme** confere os arquivos por SHA-256 e continua o mesmo pedido. Se o worker reiniciar durante um render, ele recoloca o pedido na fila. Uma pausa solicitada permanece pausada. Uma sequência interrompida no meio recomeça no seu início. O worker junta os trechos com cópia do vídeo e codifica o áudio final uma vez. O MP4 aparece para reprodução e download no painel. Os checkpoints e o filme acompanham o ZIP do projeto.

---

## Fonte [docs/08_SONUS_AUDIO.md](docs/08_SONUS_AUDIO.md)

# 08 — Sonus e Musica

## Musica

A criação musical tem entrada própria na Home e na barra lateral em **Musica** (`#musica`). O destino inicial é a Galeria avulsa. Escolha o motor e o perfil, acompanhe a porcentagem e ouça a faixa na mesma tela. Para associar uma nova faixa a um projeto, escolha-o em **Salvar em**. O histórico acompanha o destino selecionado.

Heavy Metal, Thrash Metal, Punk Rock e Death Metal funcionam nos dois motores sem digitar direção. Personalizado aceita uma descrição livre. No modo com vocal, é possível fornecer a letra ou pedir ao Qwen que a escreva.

O Codex registra a autorização na fila do ARTIFEX. O compositor Qwen local reutiliza as instruções de gênero e o contrato de arranjo do Maestro. Uma consulta textual autorizada ao Gemini Decision confere o plano. O YuE2 usa o arranjo para criar partitura ABC e áudio no ComfyUI dedicado. O ACE-Step 1.5 Turbo recebe a direção, o andamento e a letra pelo runtime local. O perfil aceita até 120 segundos, com mínimo de 6 para YuE2 e 10 para ACE-Step. O histórico reúne o player, o WAV estéreo para revisão e a composição do Qwen.

O adaptador localiza o Studio no checkout irmão `maestro/pemara/services/studio` ou em `ARTIFEX_MUSIC_STUDIO`. O checkpoint YuE2 fica em `models/checkpoints` do ComfyUI do ARTIFEX. O catálogo verifica o SHA-256, os nós, o compositor local e os arquivos do motor. [Checkpoint e licença do YuE2](https://huggingface.co/Comfy-Org/YuE2/blob/main/checkpoints/yue2_3b_int8_convrot.safetensors)


## Voz e locução

Sonus reúne **Texto para voz**, **Trocar voz de vídeo**, **Minhas vozes** e **Histórico**. O Drama 3 é o único motor de texto para voz e clonagem. O perfil `sonus_drama3_ptbr_v1` gera WAV mono PCM de 16 bits e 44,1 kHz a partir de até 600 caracteres. Narrador, Locutor, Voz grave e Entusiasmado são perfis de interpretação do mesmo motor. [Modelo Drama 3](https://huggingface.co/fishaudio/drama-3)

Para clonar a própria voz, o usuário importa ou seleciona um WAV ou MP3 de 1 a 60 segundos, informa a transcrição exata e autoriza seu uso no projeto. A referência passa a aparecer no roteiro. A opção de permitir também a troca de voz exige uma referência de até 30 segundos. Revogar encerra o vínculo ativo e remove sua referência e hash. O áudio original permanece na Biblioteca. Os vínculos do piloto aceitam a autorização declarada pelo titular da própria voz.

Em **Trocar voz de vídeo**, o usuário importa ou seleciona um MP4, WAV ou MP3 de até cinco minutos e escolhe uma faixa de áudio e uma voz autorizada. O Seed-VC reaproveita a fala e seu tempo. Quando solicitado, HTDemucs separa a fala e o worker recombina o fundo após a conversão. A prévia toca o vídeo original com a nova voz sincronizada e o download entrega o WAV de 44,1 kHz. O worker confere a contagem de amostras contra a duração do original antes de publicar.

O App Server encaminha a autorização do turno à fila via MCP. O worker verifica escopo e integridade das referências antes de rodar e publicar, e grava duração, SHA-256 e forma de onda. O Histórico mostra os jobs e os resultados. **Sonorizar vídeo** abre a montagem com trilhas de voz, música e efeitos. Na exportação a 24 fps, o posicionamento usa 2.000 amostras a 48 kHz por quadro. A criação nativa de efeitos segue indisponível.

O launcher aceita `-Drama3Source`, `-Drama3Models`, `-SeedVcAdapter`, `-SeedVcCli` e `-SeedVcModels`. Os caminhos são repassados ao backend e ao worker. O adaptador Seed-VC confere a revisão por hash dos módulos do Maestro usados no subprocesso. As licenças do modelo e dos componentes do runtime têm condições próprias, incluindo a restrição de uso do codec derivado de s2.cpp. [Aviso de licenças do runtime Drama 3](https://raw.githubusercontent.com/Eng-Ahmd/drama-3-windows/main/NOTICE.md)

## Escopo de produção e funções previstas

1. **Música:** instrumental / com letras; estilo, andamento opcional, idioma, duração-alvo, estrutura verso/refrão, voz masculina/feminina ou nenhuma, referências autorizadas.
2. **Narração:** texto, idioma pt-BR, voz escolhida, emoção, velocidade, pausas, biblioteca de vozes, formato de exportação.
3. **Clonar voz:** fornecer gravação do próprio usuário ou com consentimento verificável; cria perfil separado, não assume titularidade da voz só pelo arquivo.
4. **Converter voz:** arquivo de entrada + perfil autorizado; ajustar sem perda de timing na medida possível, declarar limitações.
5. **SFX:** ação, intensidade, duração, ambiente, variações; guardar efeitos no projeto.
6. **Sonorizar vídeo:** vídeo aprovado + trilha/ambiente/SFX, alinhamento por frame/timecode, exportação separando stems quando suportado.

## Motores

Adapter para motores de áudio locais compatíveis com GPU/CPU. Inventariar os já instalados antes de instalar novos (sem claims de compatibilidade por nome). Validar novos motores de voz, transcrição ou Foley **somente após validar licenças, versão e qualidade**. ElevenLabs/cloud só opt-in com aviso de custo e privacidade. Não incluir chaves ou endpoints cloud reais no frontend.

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

## Fonte [docs/09_CODEX_MCP.md](docs/09_CODEX_MCP.md)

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

---

## Fonte [docs/10_OPEN_SOURCE_REFERENCIAS.md](docs/10_OPEN_SOURCE_REFERENCIAS.md)

# 10 — Projetos open source a estudar, extrair e adaptar

## Aplicações selecionadas para o percurso de produção

OpenField orienta a escolha visual de câmera. IV Studio orienta o elenco recorrente. O guia [Imagination Studio / Slate](https://github.com/Keys-Wasserman/Imagination-Studio-by-keys-Wasserman/blob/main/docs/user-guide.md) descreve organização por cena, elenco, locação e plano. [OpenX Flow](https://github.com/OpenX-Inc/flow) documenta o encadeamento pelo último quadro. A implementação ARTIFEX usa seus próprios registros de mídia e o worker H3. O Imago já usa React Konva para editar a seleção e adota o fluxo de edição regional e expansão estudado no InvokeAI. As revisões, licenças e atribuições das integrações estão no [registro de extrações](docs/EXTRACOES.md).

**IMPORTANTE:** esses repositórios são fontes técnicas, não “bases que serão coladas juntas”. O código da aplicação principal será novo. Clonar com `scripts/baixar_referencias.ps1` apenas em `_references/`, usar commits fixados em `references/open_source_lock.json`, não instalar dependências, não executar scripts sem revisão.

## Prioridades

### A. IV Studio — https://github.com/hollisorg/iv-studio

Licença do repositório: **MIT** (ver arquivos de terceiros). É o estudo prioritário de experiência de produto (filmes, projetos, personagens, shots, voice/music, templates, LoRAs, agentes e revisão por take). **O que aprender:** modelos de dados, métodos de montagem, inspector, organização de projetos, integração com ComfyUI, UX do fluxo filmes. Não copiar marca, imagens comerciais ou demonstrações de terceiros.

Riscos: é Electron e bastante integrado; **não copiar shell Electron inteiro para Tauri**. Identificar módulos independentes reaproveitáveis com licença. Diretório de estudo, sem alterar upstream.

### B. OpenField — https://github.com/wexloops/openfield

Licença: **MIT**. Prioritário para Comfy API v2, presets, câmera, Scene Director, Cast, Stage 3D, comparador/lojas de LoRAs, workflow JSON e controle de jobs. Arquivos para inspeção: `server/engine.ts`, `server/loras.ts`, `server/scene.ts`, `server/graphs/`, `src/catalog.ts`, `src/stage*.ts`, `src/Loras.tsx`.

Riscos: modelos/workflows e custom nodes são específicos; requisitos no README incluem ComfyUI 0.38+ e GPU de vídeo de 24 GB+. **Não atualizar o ComfyUI do Maestro** para adaptar OpenField; testar runtime DEV isolado ou usar apenas lógica independente.

### C. InvokeAI — https://github.com/invoke-ai/InvokeAI

Licença principal do repo: **Apache-2.0**; auditar licenças dos componentes/subprojetos, modelos e pesos. Prioritário como *referência* de Canvas, inpainting/outpainting, segmentação, seleção por máscara, camadas e gestão de imagens. O ARTIFEX implementou o editor com React Konva e salva cada correção ou expansão como nova versão. Não copiar o backend completo do InvokeAI nem assumir compatibilidade com H3/ComfyUI.

### D. Comfy API Proxy — https://github.com/Comfy-Org/comfy-api-proxy

Licença: **MIT**. Avaliar acesso a operações e eventos padronizados, sem inventar endpoints, e isolamento do runtime. Conferir compatibilidade com ComfyUI instalado. Se incompatível, adapter via API nativa padrão até qualificação.

### E. React Konva — https://github.com/konvajs/react-konva

Licença: **MIT**. Ferramenta de UI canvas com interações, bounding box/transform, máscara e elementos. Validar desempenho e necessidade de WebGL/OffscreenCanvas antes de escolher para arquivos gigantes.

### F. OpenTimelineIO — https://github.com/AcademySoftwareFoundation/OpenTimelineIO

A API usa a distribuição OpenTimelineIO 0.18.1 (Apache-2.0) para exportar a revisão selecionada em OTIOZ, com os cortes, as lacunas, as faixas e suas mídias. O FFmpeg renderiza o vídeo de exibição. O teste reabriu o pacote no programa oficial `otiotool` e conferiu os quadros e os hashes das mídias. [Montagem de exemplo](evidence/artifex_comunidade_montagem.otioz)

## Referências adicionais apenas para estudo

- Drama Studio — GPL-3.0, **não copiar código para produto fechado** sem obrigação de copyleft analisada.
- AI Video Production Editor — GPL-3.0-or-later, mesma restrição. Inspirar fluxo, não importar trechos.

## Matriz de aproveitamento

| Recurso | Referência prioritária | Abordagem ARTIFEX |
|---|---|---|
| Projetos e elenco | IV Studio | Ficha própria por personagem e cena, com figurino e referências que abrem no Cinema |
| Catálogo de LoRAs e compatibilidade | OpenField | Identificação da família dos tensores e verificação por modo e SHA-256 no Pika Flex |
| Direção de câmera, preset de cena | OpenField | Catálogo de direção textual adaptado. O H3 Base também oferece zoom central guiado, testado em Draft horizontal |
| Canvas de edição/inpainting | InvokeAI + React Konva | Pincel, borracha, zoom e máscara reeditável. Correção regional e expansão salvas em novas versões |
| Música, vozes, aprovações de agente | IV Studio | Criar adapters de áudio e MCP |
| Comfy runtime e eventos | Comfy API Proxy | Avaliar integração por serviço separado |
| Timeline e exportação | OpenTimelineIO + FFmpeg | Exportação por revisão com mídias em OTIOZ e renderização em MP4 pelo FFmpeg |

## Processo de extração aprovado

1. Pin SHA, coletar LICENSE, THIRD_PARTY_NOTICES e testes do módulo.
2. Registrar `source file`, `commit`, `license`, `what/why`, dependências, testes e mudanças em `docs/EXTRACOES.md`.
3. Preferir interfaces/contratos e tradução de conceitos em vez de copiar grandes pastas.
4. Se copiar arquivo MIT/Apache, preservar copyright/aviso/licença no pacote final, identificar mudanças.
5. Rodar teste isolado, registrar benchmark/artefato, só então integrar em runtime DEV.
6. Qualquer atualização upstream deve passar novamente por revisão de licença, API e regressão.

**Uma licença permissiva do aplicativo não autoriza redistribuição irrestrita dos pesos de modelos, fontes, imagens, vozes ou arquivos de exemplo.**

---

## Fonte [docs/11_SEGURANCA_LICENCAS.md](docs/11_SEGURANCA_LICENCAS.md)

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
- O worker mede os recursos disponíveis e aguarda memória suficiente. Descarga de cache exige fila ociosa, identificação do runtime e autorização.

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

### Inventário dos motores do ARTIFEX

[Inventário de licenças](references/model_licenses.json) reúne as fontes, as revisões disponíveis, os SHA-256 e os termos declarados para os componentes dos 14 motores do catálogo. No ARTIFEX, abra **Modelos → Origem e licenças**. Para uma LoRA, o catálogo compara nome e SHA-256 com o registro antes de exibir termos associados ao arquivo. Um cartão sem licença ou uma instalação sem origem rastreável recebe status **a confirmar**.

Os acordos do MiniMax H3 de vídeo e de imagem têm condições próprias para território, usuários e serviço hospedado. Os termos do Qwen-Image 2.1, do YuE2 e do codec local do Drama 3 têm condições de uso não comercial ou licenciamento separado. A lista preserva a distinção entre os termos dos pesos e os do software. [MiniMax H3](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) · [MiniMax H3 Image](https://huggingface.co/MiniMaxAI/MiniMax-H3-Image/blob/main/LICENSE) · [Qwen-Image 2.1](https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE) · [YuE2](https://huggingface.co/Comfy-Org/YuE2) · [Aviso do Drama 3 Windows](https://github.com/Eng-Ahmd/drama-3-windows/blob/main/NOTICE.md)

Os registros informam a evidência encontrada. A validação de finalidade e distribuição usa os termos dos titulares e, quando exigida, a autorização correspondente. A LoRA Qwen Detail Fix e o derivado textual instalado no Ollama ainda têm documentação de licença pendente.

## Auditoria pré-release

- SBOM, lockfiles, atualização de dependências com CVE scan, assinatura de instalador (quando disponível), verificação de plugins, testes de upload/SSRF/path, documento de licenças, políticas de privacidade e backup/recovery.

---

## Fonte [docs/12_TESTES_ACEITE.md](docs/12_TESTES_ACEITE.md)

# 12 — Testes, qualidade, Definition of Done

## Teste final de produção do estúdio

1. Abrir a criação avulsa do avatar sintético e copiar para um projeto. Conferir SHA-256 e IDs distintos.
2. Abrir a cena por link. Escolher o personagem, gerar duas interpretações H3 via Codex e registrar no mesmo take. Conferir motor, origem, conclusão, progresso e arquivos.
3. Abrir o comparador. Preparar o quadro 123 da versão A e usá-lo em um terceiro render. Conferir PNG, nova referência e vídeo após fechar e reabrir a interface.
4. Exercitar revisão, versão aprovada na timeline, nova revisão, exportação e reabertura em base de teste. Na sessão principal, apresentar A e B ao proprietário antes de registrar uma decisão artística.
5. Registrar versão, comandos, três recibos, hashes, quantidade de quadros, duração e eventuais falhas. Conferir o acesso remoto em um navegador sem sessão prévia e repetir o fluxo com login do Maestro.

## Pirâmide de testes

- Unitários: schemas, compatibilidade LoRA, capabilities, regras de duração, timestamps, paths, upload MIME, seleção de engine.
- API: CRUD projects/scene/takes, paginação, idempotência, revisão otimista, estados de jobs, autorização, recebimento de upload.
- Contract tests: adapter Comfy fake server sem GPU, FFmpeg com fixture local, MCP com servidor simulado.
- E2E no navegador: Home, modos, seleção, projeto, biblioteca, versões, timeline, teclado e responsividade. No domínio, conferir login Maestro e isolamento da API.
- GPU smoke: somente com autorização do operador e ComfyUI DEV/revisão fixada; teste minúsculo, sem matar sessão de IA local.

## Fase 00 (fundação)

- `npm run typecheck`, `npm run build`, `pytest -q` (quando projetos criados) passam.
- Home mostra azul #12355B, laranja #FF6A00 e branco. Cinema, Imago e Sonus alteram o contexto do campo de pedido ao Codex e preservam os rascunhos da sessão.
- Enviar ao Codex fica desabilitado enquanto a ponte estiver indisponível. A Home mostra o estado retornado pela API.
- API /health e /capabilities respondem versão, checkedAt e status.
- Portas loopback e nenhuma escrita em diretórios Maestro.

## Fase 01 (UX)

- 1440x900, 1280x720, 390x844 sem scroll horizontal; foco e teclado íntegros; acessibilidade básica.
- O pedido em linguagem natural chega ao Codex via App Server. A interface apresenta resposta, falha de conexão e recuperação sem perder o rascunho.
- Nova criação com vídeo pode pedir duração 5/10/15 ou 30/60, tratando durações maiores como sequência quando necessário.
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
- Um pedido feito ao Codex atravessa o MCP, entra na fila e recebe o recibo do motor qualificado.

## Fase 04 (Cinema)

- Criar personagem e referências, episódio, cena, take, três versões, aprovar uma e rejeitar outra; mudanças não destrutivas.
- Reabrir projeto recupera ordem, decisões e parâmetros exatos.
- Montar 2 vídeos + música/SFX existentes em timeline e exportar MP4 válido com áudio e ffprobe.
- Na aba Continuação e edição, o Codex faz um corte solicitado por conversa e apresenta uma nova revisão. A versão anterior da timeline continua acessível.

## Fase 05 (Sonus)

- Motor sem instalação não mostra "pronto"; voz e música têm limites por engine.
- Clonagem bloqueada sem consentimento; áudio original e output versionados; revogação/retention testadas.
- Áudio e vídeo final com sincronização verificada, faixa de tempo consistente.

## Fase 06 (Codex MCP)

- Codex encaminha o pedido com a autorização do host. O projeto e os jobs existentes podem ser consultados se o App Server ficar indisponível.
- Ferramenta MCP aceita somente project IDs legítimos; rejeita caminhos arbitrários, comandos, campos extras.
- Falha de Codex não cancela worker em execução.
- Rascunhos de plano e de revisão pertencem ao projeto autorizado. A interface permite reabri-los antes de criar uma montagem.
- Após timeout, perda da resposta de envio ou reinício da API, consultar o mesmo turno recupera o resultado persistido. Verificar que a fila e a montagem receberam uma única operação.

## Fase 08 (revisão web)

- Do build de produção, renovar uma sessão vencida em outra aba e retornar ao rascunho. A verificação do acesso atualiza consultas e capacidades sem reenviar pedidos.
- Restaurar um ZIP numa base vazia e comparar o arquivo original. Simular falha após a publicação dos arquivos, verificar a reversão e repetir a importação do mesmo ZIP.
- Testar build, contratos, API e jornada Edge no Windows com dados isolados e App Server de teste. Medir o percurso fixo de criação simulada, edição, exportação FFmpeg e restauração.

## Evidências por fase

Cada fase gera `evidence/fase_NN.md` com commit SHA, máquina/versões relevantes, comando de build/teste, resumo pass/fail, prints/logs redigidos, screenshots, regressões/limitações. Não dizer “testado” sem executar.

## Gate final básico

- Projeto não perde dados durante reinício.
- Fontes de LoRAs e modelos não mudam sozinhas.
- Geração não pode ter saída falsa.
- Gestão de GPU não interfere em trabalhos antigos.
- Somente módulos prontos aparecem como operacionais.

O [ensaio Nilo na oficina](evidence/producao_nilo_20261124.md) registra a jornada executada, os arquivos e o limite entre verificação técnica e revisão humana.

O [piloto O último trem](evidence/fase_24_cinema_exportacao.md) registra o teste de reconciliação do Cinema e a comparação de duas exportações da mesma revisão pelo domínio. Para repetir a comparação, decodifique o mesmo quadro nos dois MP4, meça a área de imagem ativa e compare o hash da faixa de áudio.

O [teste Travessia](evidence/fase_25_filme_com_retomada.md) exerce a montagem de sequências e a exportação acima dos limites de uma única timeline. O aceite cobre interrupção após um checkpoint, recarga da página, retomada do mesmo pedido, identidade das partes, decodificação completa do MP4, conferência das emendas audiovisuais e restauração do projeto.

---

## Fonte [docs/13_ROADMAP_E_TAREFAS.md](docs/13_ROADMAP_E_TAREFAS.md)

# 13 — Plano de implantação do estúdio

Responsável de engenharia: Codex. O proprietário define o produto e decide a aprovação artística. O objetivo desta entrega é fechar uma produção curta na sessão principal, da imagem avulsa à comparação e à continuação.

| Ordem | O que implantar | Onde | Critério para avançar |
| --- | --- | --- | --- |
| 1. Paridade | Confrontar registros ativos, aposentadorias, âncoras, presets e modos; separar render comprovado de capacidade consultada | Catálogo FastAPI, seleção do Cinema e do Imago | [Matriz por motor e fonte](docs/15_MIGRACAO_MAESTRO.md) |
| 2. Galeria e elenco | Copiar criação para projeto com rastreio, abrir referência da ficha no gerador | Galeria avulsa, Assets, CinemaBoard | Mesmos bytes, IDs distintos, repetição segura, referência preenchida |
| 3. Direção e versões | Ver a cena, selecionar movimento e estilo, gerar variação, comparar e preparar âncora | Estrutura do projeto, Cinema, FFmpeg e Biblioteca | Controle de câmera explícito, dois players e quadro reproduzível |
| 4. Validação técnica | Exercitar a jornada na interface e executar as regressões de contrato, revisão e timeline | Edge, API e worker local | Três recibos, mídia íntegra, metadados e reabertura |
| 5. Revisão humana | Escolher versão, comparar o encadeamento, inserir versão aprovada na montagem | Cena e Continuação e edição | Decisão do proprietário associada ao hash e nova revisão salva |

## Resultado desta implantação

As etapas 1 a 4 chegaram ao [ensaio de Nilo na oficina](evidence/producao_nilo_20261124.md). A prévia A + C está na Biblioteca e as três versões podem ser revistas na cena. Na etapa 5, o proprietário escolheu a V2 (`0d1303cd`) de A saudação. A revisão 4 da montagem guarda o MP4 aprovado. A mudança de cor entre takes e os artefatos circulares observados em A exigem avaliação antes de usar o material em uma entrega final.

## Implantação seguinte

O Imago permite [editar uma seleção](evidence/imago_edicao_mascara.md) e [expandir as bordas](evidence/imago_expansao_bordas.md) em versões recuperáveis. A expansão foi exercitada com Qwen-Image 2.1 no runtime dedicado.

Qualificar por motor os perfis físicos de câmera, referências múltiplas e LoRAs herdadas. Na publicação web, verificar acesso no domínio, restauro de backup e recuperação após interrupção. Cada item entra na interface após testar a ação no runtime dedicado.

A [Fase 09](evidence/fase_09.md) entregou a conferência de entradas dinâmicas de referência no seletor, na API e no worker. Ela aprofunda a verificação do zoom guiado e dos adaptadores Pika por modo e registra quais combinações têm vídeo comprovado.

A [Fase 10](evidence/fase_10.md) fecha a primeira implantação técnica. O catálogo expõe a origem e os termos dos motores e LoRAs, com status para evidências pendentes. Os SBOMs e as verificações de restauro completam os itens A-008 e A-018 no escopo de engenharia.

A [Fase 11](evidence/fase_11.md) inicia a segunda implantação com **Câmera 3D** na estrutura da cena. O criador salva os enquadramentos de abertura e encerramento e percorre a trajetória em um cenário de referência. O uso de trajetórias físicas na geração será qualificado por motor.

A [Fase 12](evidence/fase_12.md) leva o plano da cena ao Cinema como direção textual. Antes de gerar, o criador pode conferir os dois enquadramentos e escolher a direção que acompanha o pedido ao Codex.

A [Fase 13](evidence/fase_13_cinema.md) reúne pedido, fila, reprodução e continuação dentro de **Cinema**. O criador escolhe um quadro do resultado para abrir o próximo take na mesma página.

A [Fase 14](evidence/fase_14_cinema.md) permite ordenar e reproduzir uma prévia com vários resultados no Cinema. A ordem fica no rascunho da aba por destino.

A [Fase 15](evidence/fase_15_aceite_cinema.md) recuperou a ponte do Codex após atualização no Windows e concluiu o piloto técnico de Nilo na fila real. O Edge conferiu a âncora final, o vídeo renderizado, a reprodução em sequência e a reabertura do take. A sessão real do Maestro no domínio e a aprovação artística seguem pendentes.

A [Fase 16](evidence/fase_16_camera.md) liga o zoom central de 1,25× do H3 Base ao plano salvo em **Câmera 3D**. O pedido e o recibo registram a cena e o plano. A qualificação inicial cobre animação Draft horizontal com posição de câmera fixa. O aceite em vídeo mede a escala e a deriva do centro ao longo dos quadros.

O primeiro controle de enquadramento do Cinema, [zoom central por duas guias no H3 Base](evidence/cinema_zoom_central.md), passou pelo worker e pela galeria. A validação em vídeo cobre o perfil Draft horizontal em uma cena ilustrada.

As fases 00 a 05 têm evidências históricas em `evidence/`. A [Fase 06](evidence/fase_06.md) entrega escopo de projeto, rascunhos e recuperação de resultados na ponte Codex e MCP. Em 25/11, o proprietário direcionou a [Fase 07](prompts/FASE_07_WEB.md) para o ARTIFEX web no domínio Pemara, com login do Maestro e render na RTX 5090.

A [Fase 08](evidence/fase_08.md) reforça a restauração de projetos e a recuperação de sessão enquanto o criador trabalha no navegador. Ela inclui dependências congeladas para o runtime web no Windows, testes isolados e medição repetível dos percursos de produção.

## Backlog de engenharia (IDs)

- **A-001:** gerar estrutura e scripts dev sem modificar o Maestro.
- **A-002:** componentes Home com sidebar e quatro entradas; tokens visuais.
- **A-003:** painel de pedidos em linguagem natural para Cinema, Imago e Sonus.
- **A-004:** API health/capabilities e schemas versionados.
- **A-005:** SQLite migrations `projects`, `episodes`, `scenes`, `takes`, `assets`, `jobs`.
- **A-006:** biblioteca com thumbnail/asset registries e checksum.
- **A-007:** catálogo `EngineRegistry` e validação capabilities.
- **A-008:** indexador LoRA + família/compatibilidade/licença.
- **A-009:** fila durável + ownership GPU + protocolo de cancelamento.
- **A-010:** adapter ComfyUI de uma engine qualificada; smoke de 1 output.
- **A-011:** projeto Cinema cenas/takes/versões/revisões.
- **A-012:** timeline versionada, edição pelo Codex e export FFmpeg.
- **A-013:** Musica e Sonus em interfaces próprias, conforme qualificação.
- **A-014:** MCP ARTIFEX com contexto, propostas e ferramentas tipadas para geração e edição.
- **A-015:** ponte Codex App Server com autorização pelo host. Começar pelo transporte na Fase 01.
- **A-016:** gateway web no domínio Pemara, sessão Maestro, logs locais e túnel separado.
- **A-017:** projeto demo original e screenshots/responsividade.
- **A-018:** catálogo de licenças, SBOM, backup/restore.

## Critério de priorização

Valor ao criador + estabilidade primeiro. Não dar prioridade a 20 motores se 1 não gera com qualidade consistente. UX simples e pipeline 100% honesto têm maior prioridade que recursos experimentais.

## Padrão de entrega por fase

- Checkpoint Git identificado pela fase, arquivos alterados, testes e pendências em `evidence/`.
- Validar schemas, regressões, comandos de build e licenças pertinentes.

## Integrações da comunidade entregues em 25/11/2026

Imago edita e reabre seleções com React Konva e gera versões regionais ou expandidas. Cinema oferece direções do catálogo OpenField, compatibilidade de LoRAs por modo e zoom central guiado no H3 Base. Em Projetos, o elenco guarda figurino e referências de cada cena para abrir o Cinema. Em Continuação e edição, cada revisão da montagem pode ser exportada com as mídias em OTIOZ. A verificação técnica cobriu a reabertura da máscara e da ficha de cena, o zoom guiado e os cortes da montagem em outra ferramenta. [Contratos da API](docs/04_API_E_CONTRATOS.md) · [Resultados e montagem de exemplo](evidence/comunidade_integrada.md)

**Ensaio de Íris em 25/11.** O worker Pika Flex concluiu o job com as duas referências da cena. O MP4 confere com o SHA-256 do catálogo e contém 124 quadros a 24 fps, em 1024 × 576. A conferência artística do figurino e das referências fica com o proprietário. [Projeto de Íris no ARTIFEX](https://artifex.pemaratech.com.br/#projetos/ee8bae01-b86c-4d52-b4db-f3a06a84edf7)

## Fase 17 · Corte por oclusão

A montagem oferece uma sugestão local de emenda, ajuste por quadro e aplicação em revisão recuperável. A qualificação técnica usa uma coluna sintética, movimento oposto, fade e plano estático. A taxa de acerto em material de produção depende de avaliação com pares rotulados pelo editor. [Evidência de execução](evidence/fase_17_corte_por_oclusao.md)

## Fase 18 · Interface Obsidian Flow Studio e runtimes locais

A interface adota o shell **Obsidian Flow Studio** em todas as rotas (`#inicio`, `#cinema`, `#imago`, `#flow`, `#projetos`, `#avulsos`, `#biblioteca`, `#sonus`, `#musica`, `#modelos` e `#perfis`), com navegação horizontal por pills no desktop, gaveta móvel, gatilho e popover de câmera em Cinema, vitrine de estilos em Imago, monitor e presets em `#flow`, `React.lazy()` nos workspaces secundários e arranque compatível com PowerShell 5.1 para todos os runtimes da RTX 5090. [Evidência da Fase 18](evidence/fase_18_obsidian_flow_studio.md)

## Fase 19 · Capas reais de projetos, cards media-first e gateway direto na FastAPI

`/v1/projects` expõe `coverUrl` real derivado do ativo visual mais recente (com fallback vetorial para áudio ou projetos arquivados em disco), cartões concluídos em `#avulsos`, `#imago` e `#cinema` destacam a mídia sem ruído de barra `100%`, `#projetos/<id>` oferece atalho direto `Abrir no Flow →`, e o gateway `:5190` encaminha `/v1/*` diretamente à FastAPI com `-BridgeToken` sem depender do Vite dev server. [Evidência da Fase 19](evidence/fase_19_capas_reais_e_gateway_direto.md)

## Fase 20 · Operação 1-clique do estúdio, portabilidade de arquivo e regressão E2E

Entrega dos scripts `scripts/start_studio.ps1` e `scripts/stop_studio.ps1` para arranque e encerramento coordenados de toda a pilha ARTIFEX com verificação de posse de processo, derivação dinâmica do rótulo de volume configurado em `project_archive.py` (`archive_volume_label`), cobertura Playwright dedicada para capas reais, popover de câmera, vitrine de estilos, cards media-first e filtros Bento, e consolidação dos manuais. [Evidência da Fase 20](evidence/fase_20_operacao_e_regressao.md)

## Fase 21 · Qualidade de vídeo no Cinema, Singularity V2, cache do gateway e auto-start

Correção da causa raiz de perda de nitidez e macroblocking nos takes do Cinema: remoção da extrapolação Spectrum (`SpectrumApplyMiniMaxH3`) em agendas de até 19 passos (mantendo 100% de passos reais do UNet para `Draft`, `Production`, `Hero` e perfis destilados de 8 passos), elevação dos tiers (`10/14/18/20` passos mantendo `Master = 20`), codificação H.264 `re-encode` com CRF `16.0` nos grafos `quick_h3.json`, `pika_native.json` e `h3_fl2va.json`, ajuste `shift_video = 12.0`, enriquecimento determinístico do prompt de coerência física, exposição do perfil `MiniMax H3 Singularity V2 (+ Áudio)` (`h3_singularity_v2`) com áudio nativo e visibilidade do seletor `Perfil do vídeo` + badge de resolução/passos na cápsula do Cinema (preservando `Motor de vídeo` recolhido em `Opções de vídeo`). No gateway `:5190` (`artifex_web.py`), adição de cache curto por `SHA-256` do cookie para leituras `GET`/`HEAD` (`ARTIFEX_SESSION_CACHE_TTL`, `5 s` em `start_studio.ps1`) com bypass em escritas e invalidação imediata em `/logout` ou `401`. Inclusão de `scripts/install_autostart.ps1` para registrar o arranque automático no Windows usando `start_studio.ps1`. [Evidência da Fase 21](evidence/fase_21_qualidade_cinema_e_cache_gateway.md)

## Fase 22 · Auto-start Windows e Sonus Foley/SFX com MMAudio local

Integração completa do motor `mmaudio_local` (`sonus_foley_v1`, 44,1 kHz estéreo) para geração de efeitos sonoros por texto (`sfx`) e Foley sincronizado a vídeos do projeto (`video_foley`) no módulo Sonus (`FoleyForm`, `FoleyRegistry`, `sonus_foley_runtime.py` isolado via `ARTIFEX_FOLEY_ROOT`/`ARTIFEX_FOLEY_CLIP`, validação de entrega PCM 16-bit 44,1 kHz estéreo e inventário de licenças MIT/Apache-2.0), atualização de `dev_start.ps1`/`start_studio.ps1`/`install_autostart.ps1` e registro efetivo da tarefa agendada `Pemara ARTIFEX Web` para inicializar todo o estúdio no logon do Windows. [Evidência da Fase 22](evidence/fase_22_autostart_e_sonus_foley.md)

## Fase 25 · Montagem por sequência e exportação com retomada

O painel **Montagem do filme** guarda uma lista ordenada de revisões das sequências. A exportação final fixa essa lista e reaproveita checkpoints verificados. O domínio exportou um filme técnico de 10 min 24 s com 51 clipes depois de interromper e retomar o mesmo pedido. [Operação](docs/07_CINEMA_E_CONTINUIDADE.md#montagem-por-sequência-e-filme-inteiro) · [Teste no domínio](evidence/fase_25_filme_com_retomada.md)

---

## Fonte [docs/14_GPU_E_OPERACAO.md](docs/14_GPU_E_OPERACAO.md)

# 14 — GPU, VRAM e operação no Windows

## Ambiente-alvo conhecido

PC principal com **NVIDIA RTX 5090 32 GB, Ryzen 9 7900X3D e 96 GB RAM**. Confirmar com inventário local no início do projeto; não codificar hardware fixo. ComfyUI, modelos, pesos e arquivos principais do Maestro permanecem onde já estão.

## Política de scheduler

- Início do job: medir VRAM total, livre e reservada + ComfyUI queue/history + processo proprietário. Se inspeção falhar, não descarregar nada.
- A fila usa a VRAM e RAM livres medidas pelo worker para decidir quando o motor pode iniciar.
- Um lease persistente com `jobId`, owner, pid, heartbeat, child ownership, model, VRAM budget estimado e timeouts; lock cross-process.
- Se o processo do worker cair: reconciliar estado do ComfyUI antes de repetir.
- Nunca matar pelo nome `python.exe`, `ollama.exe`, `comfyui.exe` nem por PID sem provar ownership.
- ComfyUI deve ficar em 127.0.0.1; prompts ativos não são interrompidos por lançamento de LLM local.
- Usuário escolhe modo `Prioridade do editor` ou `Prioridade de render` com explicação e autorização explícita.

## Capacidade real vs estimativa

O primeiro perfil Imago usa admissão de 28 GiB de VRAM livre e 32 GiB de RAM disponível antes de iniciar um prompt. O valor de VRAM é uma margem operacional baseada na bancada H3 Image local. O worker lê a fila no runtime dedicado, guarda um lease exclusivo na raiz de dados e usa o `jobId` como `prompt_id`. Uma resposta de submissão perdida leva à reconciliação por esse identificador. O worker mantém o job em `WAITING_FOR_RESOURCES` enquanto houver fila ativa ou memória insuficiente.

- VRAM estimada por motor vem de benchmark local registrado. Sem dados, classificar `unknown` e exigir preflight/smoke.
- Duração e resolução do render não implicam capacidade do modelo. Cine visual "1080p" pode ser 720p nativo + upscale; UI deve explicar.
- O arquivo de vídeo recebe hash, ffprobe, duração, fps e tipo real.

## Paths e isolamento

- `ARTIFEX_ROOT` configurável, sugerido `E:\Pemara\artifex`.
- `ARTIFEX_DATA_ROOT` configurável; perfil e mídia fora do repositório Git. Separar caches temporários.
- Runtimes DEV no diretório próprio. Nunca `pip install -U` na instalação Python/ComfyUI do Maestro.
- O gateway web publica a interface e encaminha as rotas autenticadas locais. A RTX 5090 e os motores continuam no computador de produção. [Operação no domínio](docs/17_WEB_DOMINIO.md)

## Telemetria de operação

- Status de GPU/fila em Recursos, não na Home; logs concisos sem dados privados; status `Idle`, `Ready`, `Busy`, `Insufficient VRAM`, `Unknown`, `Error` e timestamp de leitura.
- Picos de VRAM e tempo de inferência por engine são métricas, mas não ficam visíveis para novatos salvo tooltip.
- Configurações e modelo ativo devem suportar restauração e rollback.

---

## Fonte [docs/15_MIGRACAO_MAESTRO.md](docs/15_MIGRACAO_MAESTRO.md)

# 15 — Como reaproveitar o Maestro sem contaminar o ARTIFEX

## Matriz de paridade levantada na instalação

| Maestro (fonte em `pemara/services/studio`) | ARTIFEX | Situação e prova |
| --- | --- | --- |
| `image_engines.py` e `retired_models.py` | Qwen, Qwen + Fix e HiDream em Imago. H3 Image também está no catálogo dedicado. | Quatro opções de imagem. Resoluções e orientações cobertas por contrato. O recibo Qwen confirma referência real. |
| `video_engines/registry.py`, `h3_workflow.py`, `h3_omni.py`, `h3_pika_flex.py` | H3 Base, V2, Omni e Pika no Cinema. Câmera fixa tem receita especializada. | Tipos de âncoras conferidos pelo catálogo. O teste desta implantação usa H3 Base com primeira âncora. A presença de arquivos de adapters antigos não habilita motores retirados. |
| `anchor_intelligence/` e `h3_scene_profiles.py` | Ficha de elenco, referências persistentes, estilo por texto, preparação de quadro | O seletor de estilo não qualifica automaticamente os adaptadores especializados de realismo e movimento. A qualificação de cada LoRA permanece individual. |
| Composição Qwen, YuE2, ACE-Step e perfis musicais | Musica avulso e por projeto | Consultar os recibos de Musica. Voz, conversão e consentimento ficam em Sonus. |

Evidências visuais, limites e escopo de GPU em [criação visual](evidence/auditoria_criacao_visual_20261124.md).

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

## Fonte [docs/16_COMPONENTES_E_ESTADOS_UI.md](docs/16_COMPONENTES_E_ESTADOS_UI.md)

# 16 — Componentes funcionais, wireframe e estados de UI

## Percurso de navegação

Home → Cinema, Imago, Sonus ou Musica. A conversa geral fica recolhida. O resultado pode permanecer na Galeria ou ser copiado para um projeto.
Em Projetos → Estrutura, a seleção de cena limita o quadro de produção aos takes daquela cena. A aba Cinema reúne o elenco e todos os takes do projeto.
A ficha de personagem contém nome, aparência e imagens. Cada imagem abre o Cinema com referência preenchida. Na comparação, **Preparar âncora** exibe o quadro exato antes de abrir outra geração.

## Mobile/narrow desktop

- Cartões se reorganizam conforme a largura. Os formulários dos geradores ocupam a área principal.
- Em 390px, a navegação fica recolhida em um menu e o campo de pedido ocupa a largura do painel. A tela mantém o scroll vertical sem transbordar na horizontal.
- Não esconder acesso ao Codex dentro de ícone sem rótulo: botão “Assistente” acessível.

## Componentes e contratos (nomes sugeridos)

- `AppShell`: topbar, sidebar colapsável, layout responsivo, theme.
- `CreativeModeCard`: ícone, title, resumo, selecção ativa.
- `QuickCreatePanel`: pedido em linguagem natural, contexto atual (`video/image/audio`) e estado da conversa com o Codex.
- `EnginePicker`: opções reais com estado `available/unknown/unavailable`, mensagens corretivas.
- `StyleProfileGallery`: filtros realismo/anime/CGI/videogame/etc.
- `AdvancedSettings`: apenas valores que a capacidade específica permite; colapsado por padrão.
- `ReferenceDropzone`: imagens/vídeos/áudio com validação e preview antes de upload.
- `ProjectCard`: miniatura real, último acesso, botão abrir, menu ações seguro.
- `ProjectWorkspace`: cenas, takes, versões, personagens, biblioteca e timeline.
- `TakeViewer`: player, timecode, marcações de problema, versões, comparador, aprovação.
- `JobProgress`: queued/waiting/running/verifying/done/failed; estimativas só quando confiáveis.
- `CodexAssistant`: conversa em Nova criação e na aba Continuação e edição, com resposta, propostas, prévia da revisão e autorização quando exigida.
- `SonusWorkspace` atende voz e narração. `MusicWorkspace` reúne motor, perfil, letra, histórico e player.

## Microinterações

- Cada módulo abre sua tela. Alternar entre a Home e os geradores mantém os rascunhos compatíveis com o contexto.
- Alterar motor atualiza durações e resoluções elegíveis; parâmetro inválido é corrigido ou bloqueado com explicação.
- Voltar a um projeto reabre a aba/cena ativa e restabelece seleção sem descartar dados.
- “Novo take” guarda versão/dados antes de render, e “Cancelar” não elimina trabalhos de outros usuários/processos.
- Toasters breves com link “Detalhes”, sem erro sumir antes da pessoa ler.
- “Enviar ao Codex” fica desabilitado enquanto a ponte estiver indisponível. A conversa conectada informa quando o motor necessário estiver indisponível.

## Estados por componente

Sempre implementar: `empty`, `loading`, `ready`, `submitting`, `success`, `error`, `offline`, `permission_required`, `disabled`. Não mostrar skeleton eterno. Empty state orienta próxima ação. Erro apresenta causa e ação recomendada. Ação em andamento não deve gerar duplicatas por clique duplo; backend protege por requestId.

---

## Fonte [docs/17_WEB_DOMINIO.md](docs/17_WEB_DOMINIO.md)

# 17 — ARTIFEX web no domínio Pemara

Abra [artifex.pemaratech.com.br](https://artifex.pemaratech.com.br/) no navegador. A tela de acesso do ARTIFEX usa a conta do Maestro. **Sair** encerra a sessão pelo Maestro. O estado do job continua na fila do computador com a RTX 5090 quando a aba é fechada.

Se a sessão expirar durante a criação, clique em **Entrar em nova aba**. Depois de entrar no Maestro, volte à aba do rascunho e clique em **Verificar acesso**. O ARTIFEX retoma as consultas. Para um pedido já enviado cujo resultado ficou sem confirmação, use **Consultar pedido**.

O túnel dedicado `artifex-web` leva as requisições HTTPS ao gateway em `127.0.0.1:5190`. O gateway serve o build React (`apps/web/dist`), renderiza a tela de acesso com o token CSRF emitido pelo Maestro em `127.0.0.1:9501`, valida o cookie de sessão antes de chamadas autenticadas — usando cache curto opcional em memória por `SHA-256` do cookie para `GET`/`HEAD` (`ARTIFEX_SESSION_CACHE_TTL`, padrão `5 s` via `scripts/start_studio.ps1`), com bypass nas escritas e invalidação imediata em `/logout` ou `401` — e encaminha `/v1/*` diretamente à API FastAPI configurada via `-UpstreamUrl`, `-BridgeOrigin` e `-BridgeToken` (mantendo o Vite local independente no desenvolvimento). O MCP e os motores continuam em loopback dedicado (`8196` para Imago e `8197` para Cinema).

Em **Projetos**, o botão **Baixar ZIP do projeto** copia o catálogo, as revisões e os originais com SHA-256. **Restaurar projeto de um ZIP** valida catálogo e originais em uma área temporária, publica o projeto quando o identificador está livre e desfaz a publicação dos novos arquivos se a operação falhar. As contas autorizadas pelo Maestro acessam o estúdio compartilhado na máquina de produção.

## Operação no computador de produção

Na preparação do host Windows, instale a API e o gateway em `storage/web/python` com as versões validadas. A sessão local usa esse Python para a API quando ele está disponível. Os workers conservam seus próprios ambientes.

```powershell
python -m venv storage/web/python
& storage/web/python/Scripts/python.exe -m pip install -r services/api/requirements.txt -c services/api/constraints-web-windows.txt
npm --prefix apps/web ci
npm --prefix apps/web run build
```

Com Maestro e os runtimes locais configurados (ou via variáveis `ARTIFEX_COMFYUI_ROOT`, `ARTIFEX_DATA_ROOT`, `ARTIFEX_DRAMA3_*`, `ARTIFEX_SEEDVC_*`, `ARTIFEX_FOLEY_*` e `ARTIFEX_TUNNEL_CONFIG`), `scripts/start_studio.ps1` sobe com um comando a instância ComfyUI dedicada do Imago, a API FastAPI, o Cinema (`-EnableCinema`), o worker de geração/timeline (incluindo Foley/SFX local via MMAudio), o gateway `:5190` apontando direto para a FastAPI (`-SessionCacheTtl 5`) e o túnel Cloudflare, enquanto `scripts/stop_studio.ps1` encerra apenas os processos registrados com posse comprovada sem tocar no Maestro (`9501` e `8188`). A tarefa agendada `Pemara ARTIFEX Web` registrada por `scripts/install_autostart.ps1` dispara `scripts/start_studio.ps1` automaticamente no logon do usuário Windows (aceita `-PrintOnly` para prévia segura dos argumentos). Em produção direta separada, `scripts/start_web.ps1 -TunnelConfig <configuração local do túnel artifex-web>` no PowerShell inicia o gateway e o túnel. A configuração e a credencial do túnel ficam na pasta privada do operador. O registro de sessão e os logs ficam em `storage/dev` e `storage/web` do ARTIFEX.

O acesso remoto depende do computador de produção ligado e dos serviços locais ativos. O gateway pode responder com a página de login mesmo quando um motor está indisponível. O catálogo e o worker confirmam a prontidão de cada motor.

[Roteamento DNS de túneis Cloudflare](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/routing-to-tunnel/dns/)

---

## Fonte [docs/EXTRACOES.md](docs/EXTRACOES.md)

# Registro de extrações open source

Preencher para cada módulo ou arquivo de código incorporado:

| Data | Origem | Commit SHA | Arquivos | Licença | Alterações | Teste | Responsável |
|---|---|---|---|---|---|---|---|
| 24/11/2026 | npm konva 9.3.22 e react-konva 18.2.14 | Releases npm fixadas por versão e integridade no package-lock | Dependências de ImageMaskEditor.tsx | MIT, avisos em apps/web/public/notices/imago-canvas.txt | Integração React escrita no ARTIFEX | Build e edição por máscara | Codex |
| 25/11/2026 | OpenField, src/catalog.ts e server/loras.ts | 1c364121cd299da3959d7c8e77e12e9295a37943 | CameraDirection.tsx e cinema_loras.py | MIT, aviso em apps/web/public/notices/openfield.txt | Direções de câmera em português e identificação de famílias adaptada aos perfis locais | Compatibilidade por modo, família e hash | Codex |
| 25/11/2026 | OpenTimelineIO, distribuição oficial PyPI | Versão 0.18.1 | services/api/requirements.txt e timeline/interchange.py | Apache-2.0, LICENSE e NOTICE em apps/web/public/notices/opentimelineio*.txt | Serialização OTIO e empacotamento das mídias | Reabertura de revisões, cortes e referências | Codex |

Qualquer cópia de código deve acompanhar licenças/avisos de copyright e uma revisão das dependências. Se não houver extração, manter este arquivo apenas como registro.

A ficha de elenco por cena segue a organização de personagens e referências do IV Studio. O fluxo de seleção e expansão do Imago segue o desenho de edição regional do InvokeAI. As implementações desses dois fluxos são locais. Os commits consultados constam em `references/open_source_lock.json`.

Na expansão do Imago, o worker monta um grafo com os nós nativos `VAEEncode` e `SetLatentNoiseMask` do serviço ComfyUI. A extensão por reflexão usa `copyMakeBorder` do OpenCV já instalado. A composição e a gravação do PNG usam o Pillow da API. O adaptador usa essas interfaces sem copiar implementações de terceiros.

---

## Fonte [contracts/README.md](contracts/README.md)

# Contratos

Os JSON Schemas e exemplos complementam o OpenAPI da aplicação. Eles registram o contrato de persistência e troca de dados entre frontend, Codex/MCP, workers e API.

`sqlite_schema_v1.sql` inicia o catálogo próprio do ARTIFEX. As migrações seguintes vivem em `services/api/app/persistence/migrations`. Os contratos públicos para projetos e mídia usam `project.schema.json` e `asset.schema.json`. Consulte `/openapi.json` da API local para os contratos de edição, ordenação, importação e backup.

As operações copy-to-project e frames recebem IDs e devolvem Asset. O OpenAPI inclui CopyRequest e FrameRequest. A API exige autenticação de sessão, limite JSON e idempotência por requestId. Exemplos e códigos de retorno estão no [capítulo 04](docs/04_API_E_CONTRATOS.md).

---

## Fonte [prompts/FASE_00_FUNDACAO.md](prompts/FASE_00_FUNDACAO.md)

# PROMPT — FASE 00: Fundação técnica

Você já leu `AGENTS.md`, `README.md` e os docs 01/02/03/13. Faça APENAS Fase 00. Não altere Maestro, pesos, ComfyUI ou instalações globais.

## Entrega

1. Preflight somente leitura do Windows: Node/npm, Python, Rust/Cargo se instalado, FFmpeg, versão do ComfyUI se já responder local, porta 8188, arquitetura. Escrever `evidence/preflight.md`; não instalar nada automaticamente.
2. Monorepo modular com `apps/web`, `apps/desktop`, `services/api`, `services/worker`, `services/mcp`, `packages/ui`, `packages/contracts`, `tests`, `evidence`.
3. Inicializar Vite React TS + eslint/typecheck e design tokens de `design/tokens.css`. Criar Home com sidebar curta, hero, 4 cartões, projetos recentes DEMO e painel Nova criação com botões que alteram contexto. Confirmar ações via estados sem render real.
4. Inicializar FastAPI em `services/api`: GET /v1/health e /v1/capabilities; a resposta correta para modelos ausentes é `unavailable`, não `ready`.
5. Criar scripts para iniciar/encerrar dev sem afetar serviços existentes; porta API dev diferente das do Maestro, configurável.
6. Testes de schema/cors/health e frontend. Capturas, validação de teclado, build e evidencia `evidence/fase_00.md`.

## Critérios de aceite

Sem scroll horizontal, sem ``Gerar`` fingindo sucesso, sem arquivos maiores que ~500 linhas sem justificativa, sem shell de usuário por HTTP, sem alterar caminho antigo. Todos os textos pt-BR e docs de como rodar.

## Resposta

Mostre diff/arquivos, o que foi executado, testes com pass/fail e próximo prompt. Se faltar dependência, diagnostique e continue sem prometer instalação.

---

## Fonte [prompts/FASE_01_HOME.md](prompts/FASE_01_HOME.md)

# PROMPT — FASE 01: Pedidos em linguagem natural

Leia `docs/03_UX_E_DESIGN_SYSTEM.md` e `docs/09_CODEX_MCP.md`. A Home tem quatro ferramentas e uma conversa geral recolhida. Implemente o transporte da conversa pelo Codex App Server com estado de sessão, resposta, erro e cancelamento. Avançado fica recolhido.

- Cinema, Imago e Sonus oferecem exemplos e preferências opcionais. O pedido continua em linguagem natural. Duração, formato, estilo e referências ficam em Avançado quando suportados.
- O bridge usa a sessão do usuário e transporta a conversa. A criação do primeiro job autorizado pertence à Fase 03.
- Renderizar disponibilidade do App Server separada da prontidão dos motores. Preservar rascunho em falhas de conexão.
- Vitrine de imagens com miniaturas somente de assets do projeto ou fixtures DEMO com identificação, nunca usar mídia externa não licenciada.

Validar transporte com fixture, respostas incrementais, cancelamento, teclado, layout em 1440x900 e 390x844 e regressão da API. Registrar o teste com a instalação local do App Server e a autorização disponível. Salvar `evidence/fase_01.md`.

---

## Fonte [prompts/FASE_02_DADOS_API.md](prompts/FASE_02_DADOS_API.md)

# PROMPT — FASE 02: Projetos, cenas, takes, assets e banco

Leia `docs/04_API_E_CONTRATOS.md`, `docs/05_DADOS_E_PROJETOS.md`, `contracts/`. Implementar SQLite WAL com migrações e testes. CRUD transacional com revision otimista, IDs opacos, path sandbox, upload validado e miniaturas. Foco: criar projeto, episódio, cena, take, registrar asset, listar biblioteca, reabrir app e recuperar tudo.

Não misture dados do Maestro e não utilize SQLite de projetos antigos. Crie fixtures do projeto demo com mídia gerada apenas se usuário fornecer; dados de texto podem ser DEMO. Teste após kill/restart, ids inválidos, path traversal, MIME falso, limite de tamanho, conflito de revision, idempotência. Registre comandos e evidência. Não implemente inferência nesta fase.

---

## Fonte [prompts/FASE_03_MOTORES.md](prompts/FASE_03_MOTORES.md)

# PROMPT — FASE 03: EngineRegistry, LoRAs e ComfyUI isolado

Leia `docs/06_MOTORES_PERFIS_LORAS.md`, `docs/14_GPU_E_OPERACAO.md` e contrato de engine. Implemente EngineRegistry (capabilities reais), indexador LoRA seguro por metadata, perfil versionado, validation `Auto`/manual, job lifecycle persistido e adapter ComfyUI de mínima superfície. ComfyUI do Maestro NÃO deve ser atualizado nem modificado.

Comece com FakeComfyServer nos testes (simula status e metadados, sempre rotulado fixture); nenhuma mídia fake na biblioteca real. Só após aceite do proprietário e preflight, smoke de um job real com modelo instalado; output verificado hash+ffprobe/Pillow. Qualquer runtime/version incompatível resulta status unavailable. Policy GPU com lock/ownership e estado WAITING_FOR_RESOURCES; preservar os processos alheios.

Conecte a conversa da Home ao caminho MCP ARTIFEX → API → worker → ComfyUI. O primeiro aceite ponta a ponta começa com um pedido em linguagem natural e termina com um job e seu recibo. Use o recorte de ferramentas em `docs/09_CODEX_MCP.md`.

Registrar evidência e perguntas abertas; não adicionar novos modelos por iniciativa própria.

---

## Fonte [prompts/FASE_04_CINEMA.md](prompts/FASE_04_CINEMA.md)

# PROMPT — FASE 04: Cinema, takes, timeline

Leia `docs/07_CINEMA_E_CONTINUIDADE.md`, `docs/05_DADOS_E_PROJETOS.md`. Implementar cenas, personagens, referências, takes, versões, revisão e board de projeto. Cada take tem modelo, seed, estilo, refs, LoRAs e recibo imutável. Comparador 2 versões, marcar frame defeituoso, rever, aprovar/rejeitar.

Timeline MVP: faixas vídeo, voz, música, efeitos; arrastar/recortar clips sem modificar mídias originais, salvar estado e exportar usando FFmpeg local. Não reproduzir todos os recursos de Premiere; primeiro export válido de duas mídias fornecidas e um áudio, com hashes/duração. Depois ampliar. Testes de continuidade e timeline. Nenhum render GPU em lote sem autorização.

Crie a aba **Continuação e edição**. Ligue a seleção da timeline à conversa do Codex e às ferramentas MCP para aplicar operações tipadas em uma nova revisão. Teste um corte pedido em linguagem natural e mostre a prévia e a revisão anterior. Quando a continuação precisar de um take novo, use o fluxo de geração da Fase 03 com as referências e permissões do projeto.

---

## Fonte [prompts/FASE_05_SONUS.md](prompts/FASE_05_SONUS.md)

# PROMPT — FASE 05: SONUS

Leia `docs/08_SONUS_AUDIO.md`, `docs/11_SEGURANCA_LICENCAS.md`. Criar UI Music/Narration/Clone/Convert/SFX/Video Sound e contratos de engine. Inventariar motores locais existentes sem instalar novos. Um provider de saída real somente após qualificação; ausência de provider = unavailable. Entrada de voz real exige consentimento, status e revogação.

Salvar assets áudios e metadados com hashes; preview, waveform, duração, stems se disponíveis, salvar na biblioteca de projeto. Sincronia FFmpeg de trilhas. Testes de ausência de consentimento, uploads inválidos, motor sem capacidade, saída corrompida, projeto reaberto.

---

## Fonte [prompts/FASE_06_CODEX_MCP.md](prompts/FASE_06_CODEX_MCP.md)

# PROMPT — FASE 06: Codex/Artifex MCP

Leia `docs/09_CODEX_MCP.md`. Complete e valide o **MCP ARTIFEX** e a ponte com o **Codex App Server** que começaram nas fases 01, 03 e 04. Preserve login do usuário e credenciais no host.

Testar escopo do projeto, aprovação pelo host, propostas, edição versionada, operações com custos, entrada não confiável, timeout e recuperação. Jobs existentes continuam e o projeto pode ser aberto se a conversa ficar indisponível.

---

## Fonte [prompts/FASE_07_DESKTOP.md](prompts/FASE_07_DESKTOP.md)

# Fase 07 — Escopo histórico

Em 25/11/2026, o proprietário direcionou a distribuição do ARTIFEX para o navegador no domínio Pemara, com autenticação do Maestro. [Escopo web vigente](prompts/FASE_07_WEB.md)

---

## Fonte [prompts/FASE_07_WEB.md](prompts/FASE_07_WEB.md)

# Fase 07 — Publicação web no domínio Pemara

Publicar o ARTIFEX em HTTPS para uso pelo navegador de outro computador. Reaproveitar as contas, o login e a verificação de sessão do Maestro. Preservar a execução local dos workers, motores, API e dados na máquina com RTX 5090.

Validar o login protegido no domínio, a rejeição de acesso anônimo, as rotas permitidas, a revogação de sessão e o caminho de mídia com requisições por intervalo. Registrar o ZIP portátil de projeto e o teste de restauração em base separada. [Operação](docs/17_WEB_DOMINIO.md)

---

## Fonte [prompts/FASE_08_REFINO_CODEX.md](prompts/FASE_08_REFINO_CODEX.md)

# PROMPT — FASE 08: Revisão profissional posterior com Codex

Você é Codex, responsável pela engenharia do ARTIFEX. Leia AGENTS.md, docs/ e evidence/; faça AUDITORIA por risco e diffs, não uma reescrita total. Valide API schemas, invariantes de banco, auth local, uploads, paths, GPU, MCP, licença das extrações, UX e acessibilidade. Classifique bloqueios P0/P1/P2.

Corrija os bugs observados com testes. Execute a suíte e o benchmark fixo, prepare a CI Windows e valide um build web limpo com o fluxo de projeto, geração, montagem, exportação e recuperação após interrupção. Confira a renovação da sessão do Maestro no navegador. Preserve a marca com azul #12355B, laranja #FF6A00 e branco. Registre os resultados e o que depende de autorização para uso de nuvem, custos ou render de alta VRAM.

---

## Fonte [prompts/RESUMO_PARA_NOVA_SESSAO.md](prompts/RESUMO_PARA_NOVA_SESSAO.md)

# Retomar a engenharia do ARTIFEX

Leia o README, AGENTS, a matriz do Maestro, o plano de implantação e a evidência mais recente. Confira a sessão e as filas antes de retomar. Preserve IDs, mídias, decisões humanas e autorizações específicas de cada execução.
