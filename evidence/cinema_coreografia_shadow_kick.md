# Cinema — ensaio do Shadow Kick com quatro guias

Em 24/11/2026, a sessão principal na porta 5180 recebeu o perfil MiniMax H3 Ref2VA · Coreografia. O formulário enviou o pedido ao Codex App Server. O backend, o worker e a instância dedicada do ComfyUI concluíram uma tentativa. O ensaio reutiliza por composição material dos figurinos da versão H3 Imagem. A direção definiu contato no quadro 32 e separação no 38. Os extremos são 0 e 123.

| Registro | Valor |
|---|---|
| Job ARTIFEX | 63c0c40d-ab51-4a2a-be3d-af39563ab132 |
| Arquivo de vídeo | 0c6a58c524de2689e103c008896fb24e7cc61cb56d915c218d8b7b3ffa417e67 |
| Workflow | 57df74e7381a274b6d664be7326be28676dc02f05bdf836b58278d2cd90454be |
| Modelo | minimax_h3_ref2va_pruned_int8_convrot.safetensors |
| Perfil | Master, 20 passos, seed 325403382911 |
| Saída nativa | Live action, H.264, 1344 × 768, 124 quadros a 24 fps, 5,167 s, silencioso |
| Execução | 199,1 s do início à conclusão, 241,3 s desde a criação do job |
| Recursos | RTX 5090, ComfyUI 0.45.0, PyTorch 2.14.0+cu130. VRAM livre antes e depois 9,51 GiB. RAM livre 22,25 e 22,16 GiB. O worker aguardou recursos antes de executar. As duas amostras externas não medem o pico. |
| Revisão remota | Projeto Maestro artifex_cage_scorpion_amanhecer_h3_v2, T04 e referência t04-comparacao-coreografia |

O histórico guarda o grafo com quatro MiniMaxH3AddGuide encadeados. A conferência da saída usou FFprobe, decodificação completa com FFmpeg e SHA-256. O Edge reproduziu o vídeo pelo Studio local. A rota de streaming aceitou Range e retornou os mesmos bytes. O portal externo exigiu autenticação. A imagem da comparação também retornou pelo catálogo do Studio.

Na V1, a perna ficou estendida nos intervalos 27–42 e 48–69. Na V2, o intervalo foi 39–57. Na nova versão, a medição local encontrou duas extensões distintas, 6–15 e 30–36. A inspeção visual mostra um golpe antecipado e clarões verdes por volta dos quadros 12 e 35. O segundo movimento se separa no tempo dirigido. O T04 permanece candidato. A galeria do projeto registra observações nos quadros 12 e 35. A leitura de poses 2D não determina força, profundidade ou contato físico. A comparação usa a amostra medida mais próxima e apresenta o seu número.

Verificações executadas no checkout:

- npm --prefix apps/web run build
- python -m pytest services/api/tests -q --disable-warnings --tb=short — 98 passaram e um foi pulado
- Envio pela tela do Cinema, preparação das quatro poses e submissão real pela sessão Codex
- Reprodução sincronizada da revisão, salto ao intervalo antecipado e comparação com o quadro de contato no Edge
- Verificação de hashes, catálogo e reprodução do T04 no Maestro

Os pedidos, recibos, guias, gráfico executável, medições e capturas da revisão ficam em storage/dev/cage_scorpion_coreografia. A telemetria MCP sanitizada fica nos dois arquivos Cinema-Coreografia em storage/dev/visual_creation. A aprovação artística permanece pendente.
