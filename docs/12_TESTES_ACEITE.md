# 12 — Testes, qualidade, Definition of Done

## Pirâmide de testes

- Unitários: schemas, compatibilidade LoRA, capabilities, regras de duração, timestamps, paths, upload MIME, seleção de engine.
- API: CRUD projects/scene/takes, paginação, idempotência, revisão otimista, estados de jobs, autorização, recebimento de upload.
- Contract tests: adapter Comfy fake server sem GPU, FFmpeg com fixture local, MCP com servidor simulado.
- E2E UI: Windows (WebView2/Tauri) e navegador; Home, modos, seleção, projeto, biblioteca, versões, timeline; test keyboard/mobile/responsividade.
- GPU smoke: somente com autorização do operador e ComfyUI DEV/revisão fixada; teste minúsculo, sem matar sessão de IA local.

## Fase 00 (fundação)

- `npm run typecheck`, `npm run build`, `pytest -q` (quando projetos criados) passam.
- Home mostra azul #12355B, laranja #FF6A00, branco; modos Cinema/Imago/Sonus alternam formulários simples.
- Nenhum botão gera mídia fictícia; engine offline mostra disponibilidade incorreta? **Teste deve falhar**.
- API /health e /capabilities respondem versão, checkedAt e status.
- Portas loopback e nenhuma escrita em diretórios Maestro.

## Fase 01 (UX)

- 1440x900, 1280x720, 390x844 sem scroll horizontal; foco e teclado íntegros; acessibilidade básica.
- Nova criação com vídeo: duração 5/10/15 e 30/60 tratados como sequência quando necessário.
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

## Fase 04 (Cinema)

- Criar personagem e referências, episódio, cena, take, três versões, aprovar uma e rejeitar outra; mudanças não destrutivas.
- Reabrir projeto recupera ordem, decisões e parâmetros exatos.
- Montar 2 vídeos + música/SFX existentes em timeline e exportar MP4 válido com áudio e ffprobe.

## Fase 05 (Sonus)

- Motor sem instalação não mostra "pronto"; voz e música têm limites por engine.
- Clonagem bloqueada sem consentimento; áudio original e output versionados; revogação/retention testadas.
- Áudio e vídeo final com sincronização verificada, faixa de tempo consistente.

## Fase 06 (Codex MCP)

- Studio funciona sem Codex; Codex consulta dados e propõe takes; **não inicia render antes da autorização**.
- Ferramenta MCP aceita somente project IDs legítimos; rejeita caminhos arbitrários, comandos, campos extras.
- Falha de Codex não cancela worker em execução.

## Evidências por fase

Cada fase gera `evidence/fase_NN.md` com commit SHA, máquina/versões relevantes, comando de build/teste, resumo pass/fail, prints/logs redigidos, screenshots, regressões/limitações. Não dizer “testado” sem executar.

## Gate final básico

- Projeto não perde dados durante reinício.
- Fontes de LoRAs e modelos não mudam sozinhas.
- Geração não pode ter saída falsa.
- Gestão de GPU não interfere em trabalhos antigos.
- Somente módulos prontos aparecem como operacionais.
