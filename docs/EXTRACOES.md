# Registro de extrações open source

Preencher para cada módulo ou arquivo de código incorporado:

| Data | Origem | Commit SHA | Arquivos | Licença | Alterações | Teste | Responsável |
|---|---|---|---|---|---|---|---|
| 24/11/2026 | npm konva 9.3.22 e react-konva 18.2.14 | Releases npm fixadas por versão e integridade no package-lock | Dependências de ImageMaskEditor.tsx | MIT, avisos em apps/web/public/notices/imago-canvas.txt | Integração React escrita no ARTIFEX | Build e edição por máscara | Codex |
| 25/11/2026 | OpenField, src/catalog.ts e server/loras.ts | 1c364121cd299da3959d7c8e77e12e9295a37943 | CameraDirection.tsx e cinema_loras.py | MIT, aviso em apps/web/public/notices/openfield.txt | Direções de câmera em português e identificação de famílias adaptada aos perfis locais | Compatibilidade por modo, família e hash | Codex |
| 25/11/2026 | OpenTimelineIO, distribuição oficial PyPI | Versão 0.18.1 | services/api/requirements.txt e timeline/interchange.py | Apache-2.0, LICENSE e NOTICE em apps/web/public/notices/opentimelineio*.txt | Serialização OTIO e empacotamento das mídias | Reabertura de revisões, cortes e referências | Codex |

Qualquer cópia de código deve acompanhar licenças/avisos de copyright e uma revisão das dependências. Se não houver extração, manter este arquivo apenas como registro.

A ficha de elenco por cena segue a organização de personagens e referências do IV Studio. O fluxo de seleção e expansão do Imago segue o desenho de edição regional do InvokeAI. As implementações desses dois fluxos são locais. Os commits consultados constam em `references/open_source_lock.json`.

Na expansão do Imago, o worker monta um grafo com os nós nativos `VAEEncode` e `SetLatentNoiseMask` do serviço ComfyUI. A extensão por reflexão usa `copyMakeBorder` do OpenCV já instalado. A composição e a gravação do PNG usam o Pillow da API. O adaptador usa essas interfaces sem copiar implementações de terceiros.
