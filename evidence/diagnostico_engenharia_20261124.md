# ARTIFEX — diagnóstico de engenharia de 24/11/2026

O ARTIFEX chegou à Fase 04 do roadmap com projetos persistentes, geração real de imagem e edição e exportação de montagens. A evidência sustenta o uso como estúdio local em desenvolvimento. A distribuição para outros computadores e a qualidade da continuação de vídeo ainda têm critérios de aceite em aberto.

## O que funciona hoje

| Área | Resultado observado |
|---|---|
| Projetos e Biblioteca | O teste no Edge criou e editou a estrutura do projeto, importou mídia, consultou o histórico, verificou o backup e reabriu o projeto em uma raiz temporária. |
| Codex e MCP | As três sessões de desenvolvimento consultadas reportaram `CODEX_SESSION_READY`. O aceite histórico de Imago registra o pedido real até a entrega. O aceite da edição conversacional da timeline identifica o App Server simulado. |
| Imago | A sessão 5178 serviu o PNG de 2560 × 1440 do job da Fase 03. Os 5.375.922 bytes conferiram com o SHA-256 do recibo. Nas três sessões, o catálogo retornou `COMFY_UNREACHABLE` para gerar uma imagem nova. |
| Cinema e timeline | Na demonstração da sessão 5180, a revisão atual era a 3. Os MP4 das revisões 2 e 3 abriram pela API e seus hashes conferiram com os recibos. O aceite registra vídeo H.264 a 24 fps e áudio AAC. |
| Continuação H3 | As sessões 5179 e 5180 indicaram `LOCAL_VIDEO_READY`. Na 5179, o job real do perfil de dois quadros terminou na segunda tentativa em `CINEMA_QUALITY_REJECTED`, com zero ativos entregues. O experimento posterior com quadro intermediário também reteve a saída por desvios de brilho ou cor. |
| Correção localizada | Na sessão 5180, o job da correção de fundo terminou e o MP4 de 373.671 bytes conferiu com o hash do recibo. A revisão humana da prévia continua `PENDING`. |
| Sonus, Forma e desktop | Sonus tem interface de pedido e escopo documentado. O catálogo consultado cobre imagem e vídeo. Falta o aceite de um job de geração de áudio. Para Forma, falta evidência de um fluxo 3D completo. A pasta do shell desktop contém apenas o marcador do diretório. A instalação limpa e recuperação em Windows pertencem à Fase 07. |

## Validação desta auditoria

| Verificação | Resultado |
|---|---|
| `python -m pytest services/api/tests -q` | 58 passaram em 74,62 s. |
| `python -m pytest tests/test_home.py tests/test_workspace_ui.py -q --tb=short` | 14 passaram em 16,30 s no Edge. API e Vite iniciados em portas próprias, com dados temporários e motores externos desabilitados. |
| `npm run build` | Compilação TypeScript e empacotamento Vite concluídos. |
| `npm run lint` | Zero erros e dois avisos de Fast Refresh, em CinemaGenerationFields e GenerationJobs. |
| `python -m ruff check services/api services/worker tests` | Passou. |
| `python scripts/validar_blueprint.py` | 22 arquivos exigidos, seis repositórios de referência e sete contratos conferidos pelo script. |
| API das sessões locais | Consultas GET de saúde, capacidades, jobs, timeline, exportações e mídia. Quatro arquivos servidos tiveram o SHA-256 recalculado. Nenhuma geração foi solicitada durante a auditoria. |

## Pendências, em ordem de engenharia

1. **Consolidar a versão em teste.** A base Git era `main` em `6367833`. Antes deste relatório havia 41 arquivos rastreados modificados e 23 novos. A suíte passou sobre esse conjunto local. Identificar os incrementos de Cinema, revisar seus diffs e repetir as verificações em um checkout limpo do checkpoint resultante. A sessão 5178 sequer expunha o campo de capacidade de Cinema retornado pelas outras duas. Identificar a sessão de referência reduzirá a ambiguidade ao testar.
2. **Fechar o aceite de Cinema.** Existe uma prévia de reparo verificável para o proprietário revisar. A geração de uma virada contínua ainda requer um take aceito. O histórico do ensaio guiado registra 13 min 13 s de espera por recursos e 121,82 s de geração para a tentativa retida. Registrar a aprovação pelo hash e verificar um pedido de edição pelo App Server real até a nova revisão, mantendo a anterior acessível.
3. **Acertar a classificação de produção no formulário inicial.** O formulário de Cinema começa com `live_action` já selecionado. A continuação e a exportação começam sem classificação e exigem seleção. Igualar o comportamento e testar o bloqueio de um pedido sem escolha evita classificar automaticamente um projeto misto ou de animação. A inspeção encontrou a divergência na interface. Não houve evidência de upscale incorreto em uma entrega.
4. **Restabelecer a disponibilidade de Imago na sessão escolhida.** O recibo e os bytes comprovam a geração anterior. O endpoint dedicado de imagem na porta 8196 estava sem listener na inspeção. A primeira verificação operacional é obter o perfil disponível na sessão escolhida.
5. **Prosseguir conforme o roadmap.** Após consolidar Cinema, o próximo marco funcional é um job de áudio do Sonus com recibo e reprodução na biblioteca. A cobertura completa de permissões e recuperação da ponte, o instalador Windows e a auditoria final continuam previstos para as fases 06 a 08.

As evidências de produção anteriores estão no [aceite do Imago](fase_03_aceite.json), no [aceite da timeline](fase_04_aceite.json), no [ensaio guiado de Cinema](h3_video_cinema_guiado_20261124.md) e no [reparo da ceramista](fase_04_correcao_mancha_ceramista.md). Os critérios de entrega estão no [roadmap](../docs/13_ROADMAP_E_TAREFAS.md) e nos [testes de aceite](../docs/12_TESTES_ACEITE.md).
