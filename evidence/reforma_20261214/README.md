# Reforma do ARTIFEX · 14/12/2026

Veja a [matriz de 42 achados e mudanças](../../docs/UX_REFORMULACAO_20261214.md) e o [manifesto SHA-256](manifest.json). Os exemplos desta pasta vêm de uma instalação isolada, com arquivos de demonstração e capacidades simuladas. O manifesto registra as medidas de 41 estados e a identidade dos 23 arquivos do pacote web.

## Verificação no Windows

| Comando | Resultado local |
|---|---|
| `python scripts/validar_blueprint.py` | 22 arquivos exigidos, 6 repositórios e 8 contratos |
| `python -m ruff check services/api scripts/test_web_windows.py tests` e `npm run lint` | Sem erros |
| `npm --prefix apps/web run build -- --outDir ../../storage/redesign14/five/dist` | TypeScript e Vite concluídos |
| `python -m pytest -q services/api/tests` com PYTHONPATH em services/api e ARTIFEX_RUN_SONUS_UI=1 | 156 passaram. O caso de corte no navegador é executado na suíte web |
| `python scripts/test_web_windows.py --dist storage/redesign14/five/dist` | 51 passaram no Edge, inclusive o caso de corte |
| FastAPI TestClient com sessão simulada | Verificação de acesso e igualdade de bytes nos 23 arquivos |

As primeiras rodadas identificaram perda de contexto de câmera e destino, saída de foco do menu e disputa ao reposicionar áudio pausado. A suíte final incorpora os ajustes. O teste de áudio passou também em três execuções adicionais. Usa WAV silencioso e mede reprodução, pausa e posição, sem avaliar qualidade sonora.

## Interface

[Login](acesso.png) · [Início](inicio.png) · [Início no celular](inicio-m.png) · [Uma foto](foto-390.png) · [Duas fotos](duas-m.png) · [Continuação](continuar-m.png) · [Montagem](montagem-m.png)

Em 390 × 844, o botão Gerar vídeo com foto ocupou de 784 a 832 px na vertical. Salvar vídeo apareceu na montagem a 349 px do topo. O excesso de largura foi zero nos 41 estados. As medidas são de janelas do Edge, sem teclado virtual de aparelho físico.

## Limites

A verificação técnica não mede facilidade de uso com compradores reais. As amostras dependem do histórico de narrações concluídas no destino. A duração é nominal por trecho, e o consumo de cota não tem estimativa. Os testes não solicitaram geração de mídia em produção. Rascunhos locais dependem da mesma sessão do Maestro. O backup local, o banco, registros privados e dados de sessão ficam fora do repositório.
