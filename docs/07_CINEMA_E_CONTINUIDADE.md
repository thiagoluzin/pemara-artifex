# 07 — Cinema, direção, takes e continuidade

## Jornada

`Projeto → Episódio → Roteiro → Personagens/Cenários → Cenas → Storyboard → Takes → Revisões → Montagem → Exportação`.

**Na Home:** clicar Cinema abre criação rápida. **Dentro do projeto:** clicar Nova cena ou Novo take. Não obrigar usuário a preencher bíblia inteira para fazer vídeo avulso; oferecer continuação guiada quando projeto cresce.

## Continuação e edição

O usuário abre a montagem no projeto e pede a mudança ao Codex em linguagem natural. A conversa recebe a revisão da timeline, a cena ou o trecho selecionado e as versões de takes que estão na montagem. O Codex aplica cortes, ordem ou ajustes nas faixas por ferramentas tipadas e apresenta a revisão criada para prévia. Quando faltar um take para continuar a cena, o fluxo consulta as referências aprovadas e envia a geração ao ComfyUI pela fila do ARTIFEX, conforme a autorização do pedido. O retorno fica vinculado ao take e ao pedido que o originou.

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
