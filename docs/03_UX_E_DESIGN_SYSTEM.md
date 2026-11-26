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
