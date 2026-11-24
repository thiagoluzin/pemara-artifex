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
