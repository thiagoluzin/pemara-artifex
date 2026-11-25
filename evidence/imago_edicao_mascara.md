# Imago · Edição por máscara

Em 24/11/2026, o ARTIFEX gerou uma versão da ilustração local *Frequência da cidade* com a lua em ciano. A entrega usou o Imago no Edge, a autorização do proprietário, o Codex App Server, o MCP do ARTIFEX e o worker do Qwen-Image 2.1. A primeira conversa expirou antes do enfileiramento. A segunda produziu um único job.

![Original e resultado na galeria do ARTIFEX](imago_edicao_mascara.png)

## Resultado conferido

O verificador releu os três arquivos pela API, conferiu os SHA-256 e comparou os pixels RGBA decodificados nas dimensões originais de 576 × 288. Dos 165.888 pixels, 2.691 mudaram. Todos os 163.195 pixels de alfa zero na máscara ficaram idênticos ao original. A mediana RGB de uma amostra de 9 × 9 no centro da lua passou de (236, 156, 131) para (6, 248, 255). A versão também tem um aro turquesa mais escuro ao redor da lua, dentro da área pintada. A revisão artística está pendente.

| Registro | Valor |
| --- | --- |
| Job concluído | `09475a5d-07dc-436c-b812-a3652df28bf9` |
| Original | `5354bfd4-5484-4cbb-a8fd-73189e648ea4` |
| Máscara | `a4bf9899-e561-4971-8617-111ce4456d8a` |
| Versão editada | `07ae83fd-4a5d-4be9-8125-a0c6fd46b2bc` |
| SHA-256 do PNG entregue | `47aff3ddce5083419199eb21bbaeaf9e08691e7eaf59af42d3b98cf7759fed10` |
| SHA-256 do workflow | `8837332033236422e07463a6550afaef38abc0bfc1557effc5d1a5b0d495eeb8` |
| Perfil e seed | `qwen_image_21_720p_landscape_v1` · `116200452613473` |

## Implementação e testes

O editor usa Konva 9.3.22 e react-konva 18.2.14 com avisos de licença distribuídos no app. O Imago salva a máscara como PNG versionado e vinculado à imagem e ao projeto. O worker envia ao motor um recorte com contexto, redimensiona o retorno para a área de origem e compõe a versão usando o alfa da máscara. O pedido é de edição por referência. A borda e a cobertura que o usuário pinta determinam onde a mudança pode aparecer.

- `python -m pytest services/api/tests -q --disable-warnings --tb=short` — 100 testes passaram e um foi pulado. Os testes específicos cobrem vínculo com a origem, restauração e composição com transparência.
- `npm --prefix apps/web run build` — TypeScript e build de produção passaram. O editor é carregado sob demanda.
- `npm --prefix apps/web run lint` — zero erros e dois avisos de Fast Refresh em CinemaGenerationFields e GenerationJobs.
- Suíte de interface no Edge com API e biblioteca isoladas — 16 testes passaram. Na sessão real, a verificação abriu a galeria, capturou a comparação, clicou em **Reabrir máscara** e confirmou o identificador da seleção recuperada.

## Medição da execução

O recibo marcou 299,86 s entre criação e início e 42,21 s entre início e conclusão. O job aguardou a disponibilidade de memória da GPU. A medição via MCP no runtime dedicado registrou ComfyUI 0.45.0, PyTorch 2.14.0+cu130 e uma RTX 5090. Antes do teste havia 30,07 GiB de VRAM e 53,04 GiB de RAM livres. Após a conclusão havia 14,48 GiB de VRAM e 54,88 GiB de RAM livres. Esses valores são duas leituras instantâneas em máquina compartilhada. O desempenho por nó e o pico de memória ficaram sem medição.
