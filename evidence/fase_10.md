# Fase 10 — Fechamento da primeira implantação do ARTIFEX

25/11/2026. Os itens A-008 e A-018 do roteiro foram concluídos no escopo de engenharia. O catálogo de origem e licenças está em **Modelos** e o Cinema exibe a evidência das LoRAs nos modos correspondentes. [Abrir Modelos no ARTIFEX](https://artifex.pemaratech.com.br/#modelos)

## Inventário

O [registro versionado](../references/model_licenses.json) cobre 14 motores e 25 artefatos ou conjuntos de componentes. A conferência confrontou o SHA-256 local de 20 arquivos com os hashes publicados, incluindo as revisões dos distribuidores em formato ComfyUI e GGUF. Os 25 registros ficaram em três situações.

| Situação | Quantidade | Evidência |
| --- | ---: | --- |
| `matched` | 19 | Arquivo identificado por hash e termos publicados. Inclui Pika FL2VA e Ref2VA, ICY Realism H3, HiDream, FastH3, YuE2 e os GGUF de voz. |
| `declared` | 4 | Termos da versão de referência do conjunto. Drama 3 e codec Windows, ACE-Step e seu encoder. |
| `unverified` | 2 | A Qwen Detail Fix tem arquivo identificado e termos próprios ausentes na página do publicador. O derivado textual do Ollama tem identificação local, com origem dos pesos e termos a confirmar. |

O catálogo de LoRAs aplica a evidência ao SHA-256 que o índice acabou de encontrar. Um arquivo substituído ou desconhecido recebe `unverified`. Os termos do modelo base, do adaptador e do runtime aparecem quando a fonte pertinente os identifica. As permissões comerciais e de acesso a terceiros seguem as exigências dos titulares. [Conversão Pika e hashes publicados](https://huggingface.co/Comfy-Org/MiniMax-H3/commit/8118df0eaf5e96acc56eed5daf5229ca81cc05cf) · [ICY Realism H3 v1.0](https://civitai.com/api/v1/model-versions/3308945) · [Arquivo Qwen Detail Fix do publicador](https://huggingface.co/e-n-v-y/Qwen-Image-2.1-Fix-v2.0/blob/045f682888e1f32977d1d7358e5022228fbac4f8/qwen2.1-detail-fix-2.0.safetensors) · [Termos do pacote Drama 3 Windows](https://github.com/Eng-Ahmd/drama-3-windows/blob/main/NOTICE.md)

## Dependências, recuperação e implantação

- `npm --prefix apps/web sbom --omit dev --sbom-format cyclonedx` gerou `storage/fase_10/web.cdx.json`, SHA-256 `f4d7c57b4ca4165d48f64f508e8c4d9760bf3b3155541fca991dae1d5cb71522`. `npm audit --omit dev` reportou zero vulnerabilidades conhecidas nas dependências de produção.
- `pip-audit -r services/api/constraints-web-windows.txt --no-deps --disable-pip --strict --format cyclonedx-json` gerou `storage/fase_10/api.cdx.json`, SHA-256 `cc33d6f6557f7c14c23844846a651575c76f03c877387c840ac6d92a6f38f86d`. O scanner reportou zero vulnerabilidades conhecidas na lista de versões auditada.
- Passaram **118 testes na suíte da API** com `ARTIFEX_RUN_SONUS_UI=1` e **22 testes no Edge** com `python scripts/test_web_windows.py --dist storage/fase_10/dist`. A suíte cobre ZIP portátil, recuperação após gravação interrompida, restauro do arquivo original e proteção contra sobrescrita. O teste novo do Edge confere os estados de licença em viewport de 390 px. O TestClient emitiu o aviso já conhecido da Starlette sobre `httpx`.
- Ruff, build TypeScript/Vite, validador de contratos e Pemara Quality Unify passaram. A API publicada respondeu com 14 motores e 25 registros, e as duas LoRAs Pika reapareceram com licença associada pelo hash. O domínio respondeu `200` no login e `401` no catálogo sem sessão.
- O build publicado usa `index-B10bvBeL.js` com SHA-256 `2ce78a46faecf9db6d67e349d7f42331a1dababbef55f4dba12d321224af620d`. O índice anterior está em `storage/fase_10/index-before.html`. O worker, os runtimes ComfyUI, o Maestro e o gateway preservaram suas identidades. Nilo continuou acessível na revisão 4.
