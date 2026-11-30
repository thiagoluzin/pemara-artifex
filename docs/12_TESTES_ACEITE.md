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

O [ensaio Nilo na oficina](../evidence/producao_nilo_20261124.md) registra a jornada executada, os arquivos e o limite entre verificação técnica e revisão humana.

O [piloto O último trem](../evidence/fase_24_cinema_exportacao.md) registra o teste de reconciliação do Cinema e a comparação de duas exportações da mesma revisão pelo domínio. Para repetir a comparação, decodifique o mesmo quadro nos dois MP4, meça a área de imagem ativa e compare o hash da faixa de áudio.

O [teste Travessia](../evidence/fase_25_filme_com_retomada.md) exerce a montagem de sequências e a exportação acima dos limites de uma única timeline. O aceite cobre interrupção após um checkpoint, recarga da página, retomada do mesmo pedido, identidade das partes, decodificação completa do MP4, conferência das emendas audiovisuais e restauração do projeto.
