# ARTIFEX · Fase 05 · Sonus

Em 24 de novembro de 2026, a sessão de desenvolvimento em `5180` passou a oferecer Sonus. A API validou os três projetos que já estavam na sessão, confirmou o heartbeat do worker atualizado e reportou a ponte do Codex, Imago e Cinema disponíveis. A migração registrou o consentimento de voz no banco do ARTIFEX. A cópia SQLite anterior à primeira migração está em `storage/dev/fase_05_sonus/artifex_antes_sonus_20261124_160112.sqlite`. O banco em uso passou em `PRAGMA quick_check`. [Sonus na sessão local](http://127.0.0.1:5180/#sonus/70c257fc-c99d-40a5-8aec-012ea8f5a41c)

## Evidência do fluxo

- O navegador enviou o pedido à ponte de teste do App Server, e a ferramenta MCP enfileirou um único job na API. A voz Microsoft Maria do Windows executou a síntese real em CPU. A Biblioteca serviu o mesmo WAV PCM 16 bits mono a 16 kHz, com 126.432 amostras e 7,902 s. A seleção de voz, a forma de onda, a reprodução do arquivo e o acesso na Biblioteca passaram no Edge. [Recibo do teste](fase_05_aceite.json) · [Captura desktop](fase_05_sonus_1440x940.png) · [Captura móvel](fase_05_sonus_390x844.png)
- A demonstração na sessão em uso disponibiliza uma cópia do WAV com SHA-256 `4b254ba6baa5904ad13c2c75b8b8214d936ac0f653222c853ed80d3cd3b1ef1a`. A mídia foi reproduzida no player da Biblioteca dessa sessão. [Ouvir a amostra](http://127.0.0.1:5180/#biblioteca/70c257fc-c99d-40a5-8aec-012ea8f5a41c/audio/b7d55cb8-c07d-4dd8-baad-ed8997fa11ed)
- O teste de API gerou outro WAV real com Microsoft Daniel, reabriu o projeto e conferiu os bytes. Na montagem de 72 quadros a 24 fps, o áudio foi inserido a partir do quadro 24. A exportação H.264/AAC manteve 3 s e, após decodificação, a voz na posição esperada atingiu correlação superior a 0,97 com o primeiro segundo do WAV. [Teste de sincronização](../services/api/tests/test_sonus.py)
- O teste de consentimento bloqueou a ausência de autorização, rejeitou a origem de outro projeto e desvinculou a referência e o hash após revogação. A comparação preservou o arquivo de origem. A entrada WAV corrompida e a falha de saída do motor foram recusadas. O catálogo devolveu a ausência da voz quando ela ficou indisponível na verificação de teste. [Contrato e estados](../docs/08_SONUS_AUDIO.md)

## Validação e limites

Ambiente Windows build 26300, Edge 158.0.4370.33, FFprobe 8.1.1, Python 3.11 e Codex CLI 0.171.0-alpha.13. Os 69 testes passaram em 100,66 s, incluindo WAV real, transporte e navegador com App Server de teste. A sessão real do Codex respondeu ao cheque de disponibilidade. O lint web devolveu dois avisos de Fast Refresh já presentes. O build, Ruff e a validação do blueprint passaram.

O inventário encontrou Qwen3-TTS Base e runtimes de música e Foley no ambiente local. Este incremento qualificou as duas vozes do Windows para narração e reutiliza as trilhas e o exportador FFmpeg de Cinema. Música, SFX, clonagem e conversão aguardam qualificação específica. O consentimento já registra a finalidade e permite revogar a referência. [Perfil e dependência do Windows](../docs/08_SONUS_AUDIO.md)

O código exercitado está nos checkpoints `ec7641a` e `300c793`.

```powershell
$env:ARTIFEX_RUN_SONUS_UI = '1'
$env:ARTIFEX_CAPTURE_SONUS = '1'
python -m pytest services/api/tests -q
npm --prefix apps/web run build
npm --prefix apps/web run lint
python scripts/validar_blueprint.py
git diff --check
```
