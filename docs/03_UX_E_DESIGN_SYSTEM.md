# 03 — UX, identidade visual e telas

A [revisão de 14/12/2026](UX_REFORMULACAO_20261214.md) registra os 42 critérios de uso. As especificações desta revisão prevalecem sobre os desenhos históricos.

## Direção de arte aprovada

**Azul-marinho, laranja neon e branco.** A segunda prévia do pacote fornece a direção visual. O início agrupa as ações por tarefa, com conversa recolhida e projetos recentes.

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
- Navegação horizontal no desktop e menu recolhido no celular. **Minhas criações** reúne os arquivos da Galeria e dos projetos.
- O campo **Descreva seu vídeo** recebe a ideia. A foto é opcional. O exemplo ilustrado pode preencher o campo sem enviar o pedido.
- A ação principal é **Criar vídeo**. Continuação, montagem, imagem, áudio e música ficam nos atalhos.
- Nos projetos recentes, Continuar edição abre a montagem do cartão. Gerenciar projeto reúne arquivamento, restauração e exclusão.
- Abaixo: Projetos recentes (miniaturas clicáveis, nome, categoria, data, número real de cenas). Estado vazio com ação “Criar projeto”.
- Cada cartão abre a ferramenta escolhida. A conversa geral fica em **Conversar com o Codex**. Em criações avulsas, a galeria é o destino inicial.
- Status GPU/fila discreto em Recursos; não abrir painel de métricas ao iniciar.

## Caminho iniciante: vídeo

O primeiro uso deve funcionar para quem conhece apenas um editor de texto e o WhatsApp Web. O critério é concluir a tarefa sem aprender os nomes dos motores, navegar pela estrutura de um projeto ou configurar a geração. Aplique a mesma regra aos novos fluxos de criação.

1. Escreva o que deve acontecer no início e use **Criar vídeo** para revisar. Também é possível escrever na próxima tela.
2. Se quiser, use **Adicionar foto**. A primeira foto sugere o formato e pode abrir a cena. Ao adicionar outra foto o aplicativo explica a mudança para referências quando o serviço tem suporte.
3. Escolha **Filmagem real**, **Animação** ou **Misturar os dois**. A escolha declara o tipo de produção. O formato inicial sem foto é horizontal.
4. Clique em **Gerar vídeo**. Acompanhe o pedido na tela e use **Baixar vídeo** quando o arquivo estiver pronto. Sem projeto, a saída fica na Galeria.

O modo simples usa o mesmo formulário de envio, autorização e acompanhamento da ponte Codex. Uma falha de anexo deve ser resolvida ou dispensada explicitamente. O texto não deve ser enviado ao escolher uma foto, corrigir o formato, tentar reconectar ou consultar o estado do pedido.

No topo do modo avançado, **← Modo simples** permite voltar inclusive com referências incompletas, câmera configurada ou edição por máscara. A troca preserva o texto no criador e mantém os ajustes exclusivos de vídeo e imagem separados durante a alternância. A máscara sem salvar exige confirmação antes de descartar. Ao sair da consulta a uma revisão antiga da montagem, o modo simples abre a revisão atual sem restaurar a antiga.

**Continuar vídeo** aceita um MP4 H.264 de até 256 MiB direto do computador. Revise o nome sugerido e use **Preparar continuação**. Também é possível partir de um vídeo existente. A imagem fica no projeto de origem. O Cinema abre com a orientação do quadro e aguarda o pedido, a escolha do tipo de produção e a autorização de geração. O novo take permanece separado até a montagem.

**Montar filme** aceita até 20 arquivos por seleção inicial e sugere um nome para o novo projeto. Também permite escolher um projeto existente. Dentro de um projeto, **Abrir montagem** leva diretamente às faixas do projeto escolhido.

**Modo avançado** mantém os controles de Cinema. **Opções de vídeo** reúne o motor e os ajustes de direção e saída. Em **Resultados**, prepare o próximo take com **Continuar do último quadro** ou **Usar quadro exibido**. As fichas de elenco e os planos de cena abrem os controles completos para preservar as escolhas do projeto.

Campos: `styleProfileId`, `durationSeconds`, `aspectRatio`, `qualityTier`, `engineId`, `referenceAssetIds`, `projectId`. Mostrar duração máxima por take, diferença entre duração total da sequência e capacidade nativa; 30/60 s pode exigir múltiplos takes. Não oferecer opção impossível sem explicação.

## Caminho iniciante: foto

**Criar imagem** abre o campo de descrição. **Adicionar foto** aceita uma referência quando o gerador selecionado suporta essa entrada. O formato acompanha a foto e pode ser trocado. **Gerar imagem** envia o pedido. Depois, use **Baixar imagem** ou **Animar esta imagem** para levá-la ao Cinema. Edição por máscara, expansão, perfis e resolução ficam no modo avançado.

## Caminho iniciante: áudio

**Criar áudio** abre **Texto para voz** com o estilo Narrador. Cole o texto, escolha a interpretação e clique em **Gerar narração**. O resultado pode ser ouvido e baixado na mesma tela. O campo salva um rascunho local no navegador. A criação avulsa usa a Galeria. No modo avançado, a troca de voz e os perfis de voz dependem do projeto e das autorizações de referência.

## Caminho iniciante de montagem

Selecione ou crie um projeto em **Montar filme**. Escolha o formato e clique em **Criar montagem**. Escolha um arquivo do computador ou do projeto e clique em **Adicionar clipe**. Cada foto fica dois segundos na tela. Vídeos e fotos entram em sequência. Áudio entra na faixa de voz. **Antes** e **Depois** trocam clipes da mesma faixa. A prévia percorre os arquivos visuais. O MP4 inclui a mixagem das faixas.

Selecione um clipe e descreva a alteração. A autorização corresponde ao pedido, ao clipe e à revisão. O envio passa pela ponte Codex. Para concluir, declare o tipo de produção, clique em **Criar arquivo MP4** e aguarde **Baixar MP4**. Os cortes precisos, as faixas separadas e a recuperação de revisões continuam no modo avançado.

## Tela projeto

- Projetos ativos abrem em **Criar** com os atalhos do projeto e até seis arquivos recentes. Cada miniatura abre o arquivo correspondente na Biblioteca. Links diretos de cena e montagem mantêm seu destino.
- **Estrutura** reúne episódios, cenas e takes. **Cinema** reúne personagens e versões. **Gerações** mostra os trabalhos do projeto. **Histórico e backup** reúne revisões e cópias. Links diretos para a estrutura abrem essa aba.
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
