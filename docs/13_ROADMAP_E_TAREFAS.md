# 13 — Plano de implantação do estúdio

Responsável de engenharia: Codex. O proprietário define o produto e decide a aprovação artística. O objetivo desta entrega é fechar uma produção curta na sessão principal, da imagem avulsa à comparação e à continuação.

| Ordem | O que implantar | Onde | Critério para avançar |
| --- | --- | --- | --- |
| 1. Paridade | Confrontar registros ativos, aposentadorias, âncoras, presets e modos; separar render comprovado de capacidade consultada | Catálogo FastAPI, seleção do Cinema e do Imago | [Matriz por motor e fonte](15_MIGRACAO_MAESTRO.md) |
| 2. Galeria e elenco | Copiar criação para projeto com rastreio, abrir referência da ficha no gerador | Galeria avulsa, Assets, CinemaBoard | Mesmos bytes, IDs distintos, repetição segura, referência preenchida |
| 3. Direção e versões | Ver a cena, selecionar movimento e estilo, gerar variação, comparar e preparar âncora | Estrutura do projeto, Cinema, FFmpeg e Biblioteca | Controle de câmera explícito, dois players e quadro reproduzível |
| 4. Validação técnica | Exercitar a jornada na interface e executar as regressões de contrato, revisão e timeline | Edge, API e worker local | Três recibos, mídia íntegra, metadados e reabertura |
| 5. Revisão humana | Escolher versão, comparar o encadeamento, inserir versão aprovada na montagem | Cena e Continuação e edição | Decisão do proprietário associada ao hash e nova revisão salva |

## Resultado desta implantação

As etapas 1 a 4 chegaram ao [ensaio de Nilo na oficina](../evidence/producao_nilo_20261124.md). A prévia A + C está na Biblioteca e as três versões podem ser revistas na cena. Na etapa 5, o proprietário escolheu a V2 (`0d1303cd`) de A saudação. A revisão 4 da montagem guarda o MP4 aprovado. A mudança de cor entre takes e os artefatos circulares observados em A exigem avaliação antes de usar o material em uma entrega final.

## Implantação seguinte

O Imago permite [editar uma seleção](../evidence/imago_edicao_mascara.md) e [expandir as bordas](../evidence/imago_expansao_bordas.md) em versões recuperáveis. A expansão foi exercitada com Qwen-Image 2.1 no runtime dedicado.

Qualificar por motor os perfis físicos de câmera, referências múltiplas e LoRAs herdadas. Na publicação web, verificar acesso no domínio, restauro de backup e recuperação após interrupção. Cada item entra na interface após testar a ação no runtime dedicado.

A [Fase 09](../evidence/fase_09.md) entregou a conferência de entradas dinâmicas de referência no seletor, na API e no worker. Ela aprofunda a verificação do zoom guiado e dos adaptadores Pika por modo e registra quais combinações têm vídeo comprovado.

A [Fase 10](../evidence/fase_10.md) fecha a primeira implantação técnica. O catálogo expõe a origem e os termos dos motores e LoRAs, com status para evidências pendentes. Os SBOMs e as verificações de restauro completam os itens A-008 e A-018 no escopo de engenharia.

A [Fase 11](../evidence/fase_11.md) inicia a segunda implantação com **Câmera 3D** na estrutura da cena. O criador salva os enquadramentos de abertura e encerramento e percorre a trajetória em um cenário de referência. O uso de trajetórias físicas na geração será qualificado por motor.

A [Fase 12](../evidence/fase_12.md) leva o plano da cena ao Cinema como direção textual. Antes de gerar, o criador pode conferir os dois enquadramentos e escolher a direção que acompanha o pedido ao Codex.

A [Fase 13](../evidence/fase_13_cinema.md) reúne pedido, fila, reprodução e continuação dentro de **Cinema**. O criador escolhe um quadro do resultado para abrir o próximo take na mesma página.

A [Fase 14](../evidence/fase_14_cinema.md) permite ordenar e reproduzir uma prévia com vários resultados no Cinema. A ordem fica no rascunho da aba por destino.

A [Fase 15](../evidence/fase_15_aceite_cinema.md) recuperou a ponte do Codex após atualização no Windows e concluiu o piloto técnico de Nilo na fila real. O Edge conferiu a âncora final, o vídeo renderizado, a reprodução em sequência e a reabertura do take. A sessão real do Maestro no domínio e a aprovação artística seguem pendentes.

A [Fase 16](../evidence/fase_16_camera.md) liga o zoom central de 1,25× do H3 Base ao plano salvo em **Câmera 3D**. O pedido e o recibo registram a cena e o plano. A qualificação inicial cobre animação Draft horizontal com posição de câmera fixa. O aceite em vídeo mede a escala e a deriva do centro ao longo dos quadros.

O primeiro controle de enquadramento do Cinema, [zoom central por duas guias no H3 Base](../evidence/cinema_zoom_central.md), passou pelo worker e pela galeria. A validação em vídeo cobre o perfil Draft horizontal em uma cena ilustrada.

As fases 00 a 05 têm evidências históricas em `evidence/`. A [Fase 06](../evidence/fase_06.md) entrega escopo de projeto, rascunhos e recuperação de resultados na ponte Codex e MCP. Em 25/11, o proprietário direcionou a [Fase 07](../prompts/FASE_07_WEB.md) para o ARTIFEX web no domínio Pemara, com login do Maestro e render na RTX 5090.

A [Fase 08](../evidence/fase_08.md) reforça a restauração de projetos e a recuperação de sessão enquanto o criador trabalha no navegador. Ela inclui dependências congeladas para o runtime web no Windows, testes isolados e medição repetível dos percursos de produção.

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

Imago edita e reabre seleções com React Konva e gera versões regionais ou expandidas. Cinema oferece direções do catálogo OpenField, compatibilidade de LoRAs por modo e zoom central guiado no H3 Base. Em Projetos, o elenco guarda figurino e referências de cada cena para abrir o Cinema. Em Continuação e edição, cada revisão da montagem pode ser exportada com as mídias em OTIOZ. A verificação técnica cobriu a reabertura da máscara e da ficha de cena, o zoom guiado e os cortes da montagem em outra ferramenta. [Contratos da API](04_API_E_CONTRATOS.md) · [Resultados e montagem de exemplo](../evidence/comunidade_integrada.md)

**Ensaio de Íris em 25/11.** O worker Pika Flex concluiu o job com as duas referências da cena. O MP4 confere com o SHA-256 do catálogo e contém 124 quadros a 24 fps, em 1024 × 576. A conferência artística do figurino e das referências fica com o proprietário. [Projeto de Íris no ARTIFEX](https://artifex.pemaratech.com.br/#projetos/ee8bae01-b86c-4d52-b4db-f3a06a84edf7)

## Fase 17 · Corte por oclusão

A montagem oferece uma sugestão local de emenda, ajuste por quadro e aplicação em revisão recuperável. A qualificação técnica usa uma coluna sintética, movimento oposto, fade e plano estático. A taxa de acerto em material de produção depende de avaliação com pares rotulados pelo editor. [Evidência de execução](../evidence/fase_17_corte_por_oclusao.md)

## Fase 18 · Interface Obsidian Flow Studio e runtimes locais

A interface adota o shell **Obsidian Flow Studio** em todas as rotas (`#inicio`, `#cinema`, `#imago`, `#flow`, `#projetos`, `#avulsos`, `#biblioteca`, `#sonus`, `#musica`, `#modelos` e `#perfis`), com navegação horizontal por pills no desktop, gaveta móvel, gatilho e popover de câmera em Cinema, vitrine de estilos em Imago, monitor e presets em `#flow`, `React.lazy()` nos workspaces secundários e arranque compatível com PowerShell 5.1 para todos os runtimes da RTX 5090. [Evidência da Fase 18](../evidence/fase_18_obsidian_flow_studio.md)

## Fase 19 · Capas reais de projetos, cards media-first e gateway direto na FastAPI

`/v1/projects` expõe `coverUrl` real derivado do ativo visual mais recente (com fallback vetorial para áudio ou projetos arquivados em disco), cartões concluídos em `#avulsos`, `#imago` e `#cinema` destacam a mídia sem ruído de barra `100%`, `#projetos/<id>` oferece atalho direto `Abrir no Flow →`, e o gateway `:5190` encaminha `/v1/*` diretamente à FastAPI com `-BridgeToken` sem depender do Vite dev server. [Evidência da Fase 19](../evidence/fase_19_capas_reais_e_gateway_direto.md)

## Fase 20 · Operação 1-clique do estúdio, portabilidade de arquivo e regressão E2E

Entrega dos scripts `scripts/start_studio.ps1` e `scripts/stop_studio.ps1` para arranque e encerramento coordenados de toda a pilha ARTIFEX com verificação de posse de processo, derivação dinâmica do rótulo de volume configurado em `project_archive.py` (`archive_volume_label`), cobertura Playwright dedicada para capas reais, popover de câmera, vitrine de estilos, cards media-first e filtros Bento, e consolidação dos manuais. [Evidência da Fase 20](../evidence/fase_20_operacao_e_regressao.md)

## Fase 21 · Qualidade de vídeo no Cinema, Singularity V2, cache do gateway e auto-start

Correção da causa raiz de perda de nitidez e macroblocking nos takes do Cinema: remoção da extrapolação Spectrum (`SpectrumApplyMiniMaxH3`) em agendas de até 19 passos (mantendo 100% de passos reais do UNet para `Draft`, `Production`, `Hero` e perfis destilados de 8 passos), elevação dos tiers (`10/14/18/20` passos mantendo `Master = 20`), codificação H.264 `re-encode` com CRF `16.0` nos grafos `quick_h3.json`, `pika_native.json` e `h3_fl2va.json`, ajuste `shift_video = 12.0`, enriquecimento determinístico do prompt de coerência física, exposição do perfil `MiniMax H3 Singularity V2 (+ Áudio)` (`h3_singularity_v2`) com áudio nativo e visibilidade do seletor `Perfil do vídeo` + badge de resolução/passos na cápsula do Cinema (preservando `Motor de vídeo` recolhido em `Opções de vídeo`). No gateway `:5190` (`artifex_web.py`), adição de cache curto por `SHA-256` do cookie para leituras `GET`/`HEAD` (`ARTIFEX_SESSION_CACHE_TTL`, `5 s` em `start_studio.ps1`) com bypass em escritas e invalidação imediata em `/logout` ou `401`. Inclusão de `scripts/install_autostart.ps1` para registrar o arranque automático no Windows usando `start_studio.ps1`. [Evidência da Fase 21](../evidence/fase_21_qualidade_cinema_e_cache_gateway.md)

## Fase 22 · Auto-start Windows e Sonus Foley/SFX com MMAudio local

Integração completa do motor `mmaudio_local` (`sonus_foley_v1`, 44,1 kHz estéreo) para geração de efeitos sonoros por texto (`sfx`) e Foley sincronizado a vídeos do projeto (`video_foley`) no módulo Sonus (`FoleyForm`, `FoleyRegistry`, `sonus_foley_runtime.py` isolado via `ARTIFEX_FOLEY_ROOT`/`ARTIFEX_FOLEY_CLIP`, validação de entrega PCM 16-bit 44,1 kHz estéreo e inventário de licenças MIT/Apache-2.0), atualização de `dev_start.ps1`/`start_studio.ps1`/`install_autostart.ps1` e registro efetivo da tarefa agendada `Pemara ARTIFEX Web` para inicializar todo o estúdio no logon do Windows. [Evidência da Fase 22](../evidence/fase_22_autostart_e_sonus_foley.md)

## Fase 25 · Montagem por sequência e exportação com retomada

O painel **Montagem do filme** guarda uma lista ordenada de revisões das sequências. A exportação final fixa essa lista e reaproveita checkpoints verificados. O domínio exportou um filme técnico de 10 min 24 s com 51 clipes depois de interromper e retomar o mesmo pedido. [Operação](07_CINEMA_E_CONTINUIDADE.md#montagem-por-sequência-e-filme-inteiro) · [Teste no domínio](../evidence/fase_25_filme_com_retomada.md)
