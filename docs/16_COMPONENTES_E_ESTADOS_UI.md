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
