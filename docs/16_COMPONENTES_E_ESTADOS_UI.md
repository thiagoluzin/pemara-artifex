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
