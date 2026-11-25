# Fase 08 — Revisão do ARTIFEX web

25/11/2026. A atualização foi instalada no [domínio do ARTIFEX](https://artifex.pemaratech.com.br/). O checkpoint local parte de `a73e02586736`, da Fase 07, e fica em `codex/artifex-fase-08-refino-web`.

## Achados

| Prioridade | Situação anterior | Verificação da correção |
| --- | --- | --- |
| P1 | A sessão vencida aparecia como indisponibilidade da API. Recarregar a aba podia descartar o rascunho. | O `401` do Maestro oferece entrada em outra aba. A verificação renova as consultas. O Edge preservou o texto e registrou zero novos envios. |
| P1 | Uma importação ZIP podia deixar arquivos no projeto ativo quando a gravação no catálogo falhava. | O restauro verifica os originais e o catálogo numa área temporária. Uma falha injetada depois de publicar arquivos reverteu as novas entradas. A repetição do ZIP recuperou as mídias com os mesmos bytes. |
| P1 | O runtime web usava cinco pacotes com 58 avisos conhecidos reportados por `pip-audit`. | API e gateway usam um ambiente Python próprio com versões fixadas. O mesmo scanner retornou zero avisos conhecidos na lista implantada. |
| P2 | A suíte dependia de ferramentas e de `jsonschema` que já existiam na máquina. | O build e os testes começaram de fonte exportada, data root vazio, `npm ci` e ambiente Python novo. O workflow Windows instala as dependências e executa a jornada. |

A fase não encontrou bloqueio P0 na jornada exercitada. Os testes defensivos cobriram origem das escritas, sessão, exclusão, upload, MIME, caminhos resolvidos, vínculos do SQLite e escopo MCP. `PRAGMA quick_check` retornou `ok`, sem violações de chaves estrangeiras. A revisão de licenças conferiu o registro das extrações e os avisos distribuídos de OpenField, Konva e OpenTimelineIO. A etapa de geração exercitou fila, cancelamento, retomada e recibos com o runtime simulado.

## Execução no Windows

- Python 3.11.9, Node 24.16.0 e FFmpeg 8.1.1. TypeScript e Vite passaram com `npm ci` e `npm run build`. ESLint terminou com dois avisos de Fast Refresh em componentes existentes. Ruff passou na API, nos testes e no executor web.
- `$env:PYTHONPATH = (Resolve-Path services/api).Path` e `$env:ARTIFEX_RUN_SONUS_UI = '1'` com `python -m pytest -q services/api/tests`. **115 testes passaram** no ambiente existente e no ambiente limpo. No limpo, o TestClient da Starlette emitiu um aviso sobre a migração futura de `httpx` para `httpx2` em testes.
- `python scripts/test_web_windows.py`. **19 testes passaram** no Edge, com backend e App Server de teste em loopback, incluindo navegação por teclado, viewport de 390 px, reabertura e recuperação do resultado de um pedido após perda da resposta. Repetido no ambiente Python limpo com o build exportado.
- `python scripts/validar_blueprint.py` validou 22 arquivos, seis referências e sete contratos JSON. `python scripts/consolidar_documentacao.py --check` conferiu os dois manuais.
- O build passou no Pemara Quality Unify com zero erros e zero avisos. O snapshot de fontes passou com cinco avisos legados de BOM do PowerShell. O procedimento web usa PowerShell 7. O `npm audit --omit dev` retornou zero avisos conhecidos em produção. SBOMs CycloneDX e logs locais estão em `storage/fase_08`.
- [Workflow Windows](../.github/workflows/windows.yml) configurado no checkpoint local. A máquina executou os testes acima. A execução hospedada em GitHub Actions permanece pendente. [Imagem oficial Windows 2025](https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-Readme.md) · [Pacote FFmpeg 8.1.1 para o runner](https://community.chocolatey.org/packages/ffmpeg/8.1.1)

### Benchmark de regressão

Três passagens dos mesmos testes em uma base temporária por execução. Os tempos são os casos individuais no JUnit. A geração usa um servidor Comfy simulado. A exportação executa FFmpeg local.

| Caso | Três passagens, em segundos | Mediana |
| --- | --- | --- |
| Pedido → MCP → worker simulado → Biblioteca com SHA-256 | 2,710 / 2,423 / 2,823 | 2,710 s |
| Pedido de edição → nova revisão → exportação FFmpeg e leitura | 3,899 / 3,545 / 4,021 | 3,899 s |
| ZIP inválido, restauração interrompida, repetição e original íntegro | 1,037 / 1,124 / 0,820 | 1,037 s |

```powershell
$env:PYTHONPATH = (Resolve-Path services/api).Path
python -m pytest -q `
  'services/api/tests/test_generation.py::test_conversation_mcp_worker_and_verified_library' `
  'services/api/tests/test_timeline.py::test_timeline_prompt_routes_through_mcp_and_exports_revision[fixed_opening]' `
  services/api/tests/test_project_packages.py
```

## Publicação e reversão

O domínio respondeu `303` na entrada, `200` no formulário do Maestro e `401 MAESTRO_LOGIN_REQUIRED` nas consultas anônimas de saúde e mídia. O gateway, em teste com sessão simulada, serviu o novo HTML e o JavaScript `index-23lmSfth.js`, SHA-256 `a4e572bb1423d9fcf91416213c3cdfef7d93949dbfdbade540d0fe70cb42cacb`. O acesso autenticado num notebook com conta real fica para a conferência do proprietário.

A API voltou a responder pelo proxy local em 3,16 s. Ficou na migração 8 e confirmou `CODEX_SESSION_READY`. O projeto, o job concluído e a consulta de rascunhos foram reabertos. Os workers, as instâncias do ComfyUI, o Maestro e o túnel preservaram suas identidades de processo. Foi guardado o HTML anterior em `storage/fase_08/index-before.html`. Os assets referidos pela versão anterior continuam disponíveis para reversão do build e para abas já abertas. O checkpoint da Fase 07 guarda o código anterior.

## Íris

O job Pika Flex `e6237bac-a57d-46c4-b915-adb5a30a82c3`, iniciado antes desta revisão, concluiu. O ativo `9e25ab36-0dbd-4c6b-8c66-14f274edbf75` contém 124 quadros a 24 fps, em 1024 × 576, por 5,166667 s. Os 1.321.808 bytes conferem com o catálogo pelo SHA-256 `7558196e46c050dbf99556c850019191757da71afbcf86582ef00f758110bf61`. A aprovação artística do figurino e das referências continua com o proprietário. [Projeto de Íris](https://artifex.pemaratech.com.br/#projetos/ee8bae01-b86c-4d52-b4db-f3a06a84edf7) · [Prévia do take](https://artifex.pemaratech.com.br/v1/assets/9e25ab36-0dbd-4c6b-8c66-14f274edbf75/preview)

## Correção após o primeiro acesso remoto

O formulário aberto no navegador devolvia `ARTIFEX_ORIGIN_REQUIRED`. A política `no-referrer` tornava opaca a origem da navegação por POST. As telas de entrada e saída passaram a usar `same-origin`. O gateway continua exigindo a origem exata do ARTIFEX e o Maestro mantém contas, CSRF, limite de tentativas e sessão. O ARTIFEX agora renderiza o formulário com sua identidade visual. [Regra de envio de Origin no Fetch Standard](https://fetch.spec.whatwg.org/#append-a-request-origin-header)

O teste no Edge submeteu o formulário com a origem gerada pelo navegador e recebeu a mensagem de autenticação do Maestro simulado. O teste do gateway também cobriu criação de sessão e limite de tentativas. Depois da atualização do gateway, o domínio respondeu `303` na entrada, `200` no formulário e no CSS e `401` na API sem sessão. A validação com a conta real segue no navegador do proprietário.
