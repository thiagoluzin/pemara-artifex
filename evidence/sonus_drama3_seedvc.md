# Sonus com Drama 3 e Seed-VC

Validação local em 24/11/2026. As amostras são sintéticas. O projeto de demonstração contém cópias dos WAVs conferidas por SHA-256. [Abrir Sonus na sessão local](http://127.0.0.1:5180/#sonus/d48d1315-5d67-422c-8243-85f86f3400fe)

| Fluxo | Resultado nativo | SHA-256 do WAV |
| --- | --- | --- |
| Drama 3 0.2.1, Narrador | PCM16 mono a 44,1 kHz, 3,344 s. A inferência encerrou no EOS após 72 quadros. | `cdd368785b4249d64274c5d07ac6dcb8faf9b24cfe1bff5a9f1c384cddfa7b85` |
| Drama 3 0.2.1, Locutor com referência | Job `a76e8d81-b7a4-4896-a324-c938630cf613`. PCM16 mono a 44,1 kHz, 141.312 amostras, 3,204 s. Worker em 67,92 s. | `cf5b3eda40a682402e9a62cd2ce60342cf60f1d339f394e0be6c2666b56db4e4` |
| Seed-VC via audio.cpp 0.8.1 | Job `f10318ef-f107-4fd9-b207-7c04d88a49a3`. PCM16 estéreo a 44,1 kHz, 220.500 amostras para o MP4 de 5 s, com fundo recombinado. Worker em 40,39 s. | `39c176fe0af1cf739d5cd869148360f15b9f9c07c748979e466cde3820250a1a` |

O piloto Narrador foi executado diretamente no runtime e levou 255,64 s na primeira carga. A diferença entre a VRAM livre antes da carga e no pico foi de 10.158 MiB. A clonagem e a conversão passaram pela fila via MCP com um App Server de teste e pelos motores reais no worker. A primeira clonagem esbarrou em um bloqueio de arquivos temporários no Windows. O ajuste isolou os temporários do diretório que o worker publica na Biblioteca e a repetição concluiu com o WAV conferido.

O teste Edge cobriu roteiro, quatro perfis, rascunho, consentimento, importação, prévia sincronizada, histórico e download com fixtures de áudio. O navegador da sessão local também abriu a página Sonus e os ativos nativos importados. A avaliação artística das vozes permanece com o usuário. [Roteiro no Edge](sonus_drama3_roteiro.png) · [Conversão no Edge](sonus_drama3_conversao.png)

- `ARTIFEX_RUN_SONUS_UI=1` e `python -m pytest services/api/tests -q --tb=short` passaram em 84 testes.
- `npm --prefix apps/web run lint` passou com dois avisos existentes de Fast Refresh. `npm --prefix apps/web run build`, Ruff no escopo Python alterado e `python scripts/validar_blueprint.py` passaram.
- A sessão principal reportou `LOCAL_NARRATION_READY` e `LOCAL_CONVERSION_READY`. O piloto de voz usou subprocessos locais.

Os recibos locais estão em `storage/dev/sonus_drama3`, nos arquivos `pilot_afafae1c/pilot_receipt.json`, `artifex_real_c934ec68/receipt.json` e `demo_atual.json`. O recibo `retirada_20261124_165218.json` lista as cinco pastas de ambiente e pesos retiradas de Chatterbox e Qwen3-TTS, os destinos de reversão, as contagens e os hashes de conferência. Os caminhos ativos foram verificados após a movimentação. As cópias ficam nos mesmos discos.
