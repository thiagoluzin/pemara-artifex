# Fase 15 — Aceite de continuação no Cinema

26/11/2026. O piloto parte da V2 aprovada de **A saudação**, no projeto **Nilo na oficina**. No Edge de testes, na origem local da produção, **Continuar do último quadro** extraiu o quadro 124 (índice 123) e preparou o H3 Base em modo âncora inicial. O pedido usou Draft horizontal e `contentKind=animation`. [Abrir Cinema do projeto](https://artifex.pemaratech.com.br/#cinema/ad48b66b-7328-417c-821a-035e0edbe4b4)

## Ponte Codex

A API de produção havia herdado no PATH o diretório de uma versão removida do Codex para Windows. A ponte agora consulta o pacote registrado se a busca no PATH falhar. A consulta roda fora do loop de eventos da API. O teste com o PATH antigo encontrou o binário atual e confirmou a sessão ChatGPT local. Após reiniciar somente a API de produção, o proxy local voltou a retornar `CODEX_SESSION_READY`. O domínio preservou a proteção de sessão do Maestro.

## Aceite do piloto

| Registro | Valor |
| --- | --- |
| Vídeo de origem | `71a2ec85-b38d-43a4-82a5-b8f7d76a1ca4` |
| Âncora derivada | `2a02831c-6eae-4ef1-b1c4-9b8138eb04f2` |
| SHA-256 da âncora | `099890ff4b3ab990168e0d9a02a7f47669b58197ded0f180ff3e38b0f5898b5e` |
| Pedido no Codex App Server | `a37f9098-f69b-4420-a745-4a573bb7b41b` |
| Job persistido pelo MCP do ARTIFEX | `0ab9dd25-a681-4e14-95aa-61745545014d` |
| SHA-256 do workflow conferido | `69fc186478d7e5bc6e1b78c44b13a25c5cb392e1fa7738f6cd421ad8183247f8` |
| Vídeo gerado | `57e66240-a00e-468a-b496-ad7809130b52` |
| SHA-256 do vídeo | `d20ade2d00a156d4ee6d9f76292180e15975582006af11068a605f5df3ca2229` |
| Versão de **O contraplano** | `bb0cdeb5-7c70-441a-afe5-62eeb00bf3f9` · revisão artística pendente |

O PNG salvo corresponde pixel a pixel ao último quadro decodificado do vídeo aprovado. No Edge, o mesmo job voltou a aparecer em **Resultados** após recarregar o Cinema. O MP4 terminou com H.264, 1024 × 576, 124 quadros a 24 fps e 5,17 s, sem faixa de áudio no perfil usado. O arquivo local foi decodificado integralmente e conferiu com o SHA-256 do recibo.

O Edge reproduziu a saudação aprovada seguida da nova continuação até o fim e recuperou a ordem ao recarregar. A nova versão foi registrada em **O contraplano** pela interface e reaberta com o mesmo SHA-256, a âncora e o recibo do job. A revisão 4 da montagem permaneceu íntegra. [Abrir o vídeo no projeto](https://artifex.pemaratech.com.br/#biblioteca/ad48b66b-7328-417c-821a-035e0edbe4b4/video/57e66240-a00e-468a-b496-ad7809130b52)

## Fila e execução

O job esperou 58 min 48 s e levou 72,84 s da admissão à gravação do resultado. O worker registrou espera por 22 GiB de VRAM e 55 GiB de RAM livres enquanto havia outros trabalhos no ComfyUI compartilhado. Leituras pontuais da RTX 5090 pelo MCP dedicado marcaram 17,14 GiB de VRAM e 9,79 GiB de RAM livres antes do pedido, e 30,08 GiB e 25,15 GiB numa leitura posterior. A segunda amostra foi feita horas depois da conclusão, com a máquina compartilhada. O tempo por nó e o pico de memória ficaram sem medição.

Passaram 123 testes da API, quatro testes focados no Edge, Ruff, validador de contratos e conferência dos manuais. O Pemara Quality Unify registrou zero erros e cinco avisos de BOM em scripts PowerShell preexistentes. Os recibos e as capturas da execução estão em `storage/fase_15_aceite_cinema/`.

O Windows negou acesso à sessão interativa do navegador. O aceite com uma conta real do Maestro no domínio permanece pendente.
