# Criação visual avulsa e continuidade — 24 de novembro

A conversa [Avaliar sistema Maestro](https://chatgpt.com/share/6b05f53d-f8f4-83e9-80ef-ec3a9f76a9f7) parte de uma auditoria do repositório público e chega à experiência aprovada para o ARTIFEX. O exemplo do proprietário é abrir um projeto, reunir seus takes e continuar uma cena escolhendo realismo, desenho ou videogame por controles visuais. A segunda prévia estabeleceu uma Home mais limpa, com azul-marinho intermediário, laranja e branco. Codex responde pela engenharia conforme a orientação mais recente.

## Sessão principal

A Home concentra Cinema, Imago, Sonus e Musica em uma única seleção. Cinema e Imago abrem em telas próprias com Galeria avulsa como destino inicial. Uma imagem da biblioteca pode voltar ao Imago como referência ou entrar no Cinema como âncora. O contrato registra os identificadores de origem e valida o projeto das imagens. O perfil estético acrescenta instruções ao pedido. O tipo de produção permanece uma escolha explícita e independente.

Imago expõe MiniMax H3 Image, Qwen-Image 2.1, Qwen + Fix e HiDream-O1. Há 32 combinações de motor, orientação e entrega. O formulário informa a resolução nativa e o redimensionamento Lanczos quando aplicável. Os dois motores com entrada de imagem habilitam referência, avatar e pessoa. A identidade é condicionada por uma imagem.

No Cinema, H3 Base e Pika Flex expõem texto, âncora inicial, duas âncoras e referência visual. FastH3 8-Step V2 expõe texto, e FastH3-Omni aceita de uma a três referências. A opção de câmera fixa usa o fluxo H3 com quadro-guia. Cada modo consulta a instalação dedicada. O perfil informa dimensões, passos e duração. Os takes nativos desta tela têm 124 quadros a 24 fps. Os pesos já existentes para HiDream, Qwen Fix, Omni e os dois adaptadores Pika foram vinculados ao runtime dedicado.

## Teste real

O formulário de Imago enviou o desenho de um robô fictício para o Qwen por Codex. O formulário do Cinema enviou o PNG produzido para o H3 Base como primeiro quadro de uma animação. Ambos passaram por Codex, worker e ComfyUI, alcançaram 100% e foram salvos na galeria. Os hashes dos arquivos conferem com os recibos.

| Entrega | Job | Saída | Fila até início | Execução | VRAM livre antes / após (GiB) | RAM livre antes / após (GiB) |
| --- | --- | --- | ---: | ---: | --- | --- |
| Imago | `6b246d43-e620-4b53-9dfa-57db493a1293` | 1280 × 720 · PNG | 0.6 s | 37.6 s | 26.36 / 14.48 | 53.74 / 56.34 |
| Cinema | `7e50fe15-6a5c-4141-bcb4-67445fd2d252` | 1024 × 576 · H.264 · 5,167 s | 125.2 s | 65.8 s | 30.08 / 5.87 | 56.37 / 41.62 |

O worker do Cinema registrou 12.040 MiB livres ao pedir 22.528 MiB. A descarga autorizada do cache de modelos do Imago com fila ociosa liberou a GPU para o take. As leituras antes/depois são amostras pontuais, em uma RTX 5090 com ComfyUI 0.45.0. O FFprobe confirmou 124 quadros a 24 fps. Os recibos e amostras estão em `storage/dev/visual_creation/`. A evidência de render desta rodada cobre Qwen com avatar sintético e H3 Base com uma âncora. A revisão artística cabe ao proprietário.

## Recursos da comunidade para adaptar

| Referência | Aplicação concreta no ARTIFEX | Trabalho de integração |
| --- | --- | --- |
| [OpenField, revisão fixada](https://github.com/wexloops/openfield/tree/1c364121cd299da3959d7c8e77e12e9295a37943) | Presets de câmera com exemplo visual, elenco reutilizável e continuidade entre takes | Traduzir cada preset em controles ou instruções do motor e validar no catálogo instalado |
| [IV Studio, revisão fixada](https://github.com/hollisorg/iv-studio/tree/cc0ff1a1839e218001997309dfd0e31c5e82e035) | Ficha persistente de personagem com rosto e voz, seleção de prévias e montagem | Vincular fichas e tomadas a identificadores da biblioteca e à autorização de voz |
| [InvokeAI, revisão fixada](https://github.com/invoke-ai/InvokeAI/tree/98b81d707dd1cd4a2b303647fdef8811fe4bce9b) | Edição localizada por máscara e expansão de imagem no Imago | Guardar máscara, geometria e versão da imagem no projeto, qualificar um workflow antes de habilitar o controle |

As três propostas são referências de implementação. Os commits e licenças de repositório estão em `references/open_source_lock.json`. A comparação de produto toma como referências os [quadros e ingredientes do Flow](https://support.google.com/flow/answer/16353334?hl=en) e a [identidade persistente do Higgsfield](https://higgsfield.ai/blog/Soul-ID-AI-Character-Consistency).

## Verificação da versão

A suíte da API passou em 94 testes e pulou o E2E optativo do Sonus. Os 14 testes da Home no Edge passaram. O build de produção e o typecheck concluíram. O lint retornou dois avisos de React Fast Refresh e zero erros. Na sessão principal, o navegador confirmou os quatro motores no seletor do Imago, os controles de modo e estilo no Cinema, o catálogo de perfis e o player da Galeria apontando para o MP4 do teste.
