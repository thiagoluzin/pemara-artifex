# Expansão de bordas no Imago · 25/11/2026

O teste partiu de *Frequência da cidade*, a imagem de 576 × 288 já disponível na galeria. No Edge, escolhemos **Expandir bordas · Qwen** e pedimos a continuação dos prédios, do céu e dos reflexos. A prévia de dimensões indicou 640 × 360 ao acrescentar 32 px à esquerda, 32 à direita, 54 acima e 18 abaixo. Zerar as quatro margens desabilitou o envio.

![Comparação na galeria do ARTIFEX](imago_expansao_bordas.png)

## Comparação dos arquivos

A verificação baixou da API o original e as duas versões, conferiu seus hashes e comparou o recorte correspondente à fonte nas coordenadas (32, 54). Cada PNG tem 64.512 pixels novos. A comparação RGBA dos 165.888 pixels originais encontrou zero alterações nas duas versões. No Edge, a versão final abriu como referência e manteve a seleção após recarregar a página.

A primeira versão mostrou uma moldura clara em torno da ilustração. Para a segunda, a guia passou a refletir a textura junto às bordas com o OpenCV. O worker misturou os primeiros oito pixels da margem com essa continuação e recolocou o original na posição exata. A diferença absoluta média por canal RGB entre pixels imediatamente vizinhos dos dois lados da junção passou de 65,885 para 0,015 numa escala de 0 a 255. Essa medição descreve a junção deste exemplo. A aprovação artística cabe ao proprietário.

| Execução | Job | SHA-256 do PNG | Espera / execução |
| --- | --- | --- | --- |
| Primeira | `6a1b1b02-4acd-47f2-8509-882719fc71f5` | `5082b6e67b4074a7d983468fb2651d0f064565503d5897304bbf03d01d38b80a` | 1,13 s / 36,94 s |
| Com correção da junção | `e69704d8-b2be-43ac-b2b6-29e953b828ad` | `80c017c3fe0b861caa6fc2a0acee8b8321dab16db43312f94fda9d06c1f0e006` | 0,93 s / 34,36 s |

O ativo final é `639f33a8-e215-4eb7-a433-9e6568edd813`. O recibo registra a seed `272765811158958`, perfil `qwen_image_21_720p_landscape_v1` e hash do workflow `b20a0127fab6407ed992e370b313a8adbf6fe02e4c0fcc9719ded8f80a6950c4`.

## Runtime e regressões

O Imago enviou os dois pedidos pelo Codex App Server e MCP do ARTIFEX. O worker usou o Qwen-Image 2.1 e os nós nativos VAEEncode e SetLatentNoiseMask no ComfyUI 0.45.0. OpenCV e Pillow já integravam a instalação. A expansão aparece quando o motor anuncia suporte. A interface oferece a comparação na galeria, a reabertura do original e o uso da versão como referência.

- API e worker · `python -m pytest services/api/tests -q --disable-warnings --tb=short`. Os casos novos cobrem margens inválidas, limite de área, vínculo com o projeto, orientação do recorte, máscara do sampler e preservação do alfa, inclusive de pixels totalmente transparentes.
- Web · `npm --prefix apps/web run build` passou. O lint terminou com zero erros e dois avisos de Fast Refresh em componentes existentes. A suíte de interface passou nos 16 casos do Edge em uma sessão isolada. A sessão com GPU também conferiu a forma dos manifestos e do recibo pelos schemas JSON.
- Medição · RTX 5090, PyTorch 2.14.0+cu130. Leituras instantâneas de VRAM/RAM livres pelo MCP antes e depois da primeira execução foram 14,48/56,55 e 14,48/61,60 GiB. A primeira leitura antecede a liberação do cache ocioso do ARTIFEX. Para a segunda execução foram 30,07/63,23 e 14,48/56,83 GiB. O pico de memória e os tempos por nó ficaram sem medição.
