# 08 — Sonus e Musica

## Musica

A criação musical tem entrada própria na Home e na barra lateral em **Musica** (`#musica`). O destino inicial é a Galeria avulsa. Escolha o motor e o perfil, acompanhe a porcentagem e ouça a faixa na mesma tela. Para associar uma nova faixa a um projeto, escolha-o em **Salvar em**. O histórico acompanha o destino selecionado.

Heavy Metal, Thrash Metal, Punk Rock e Death Metal funcionam nos dois motores sem digitar direção. Personalizado aceita uma descrição livre. No modo com vocal, é possível fornecer a letra ou pedir ao Qwen que a escreva.

O Codex registra a autorização na fila do ARTIFEX. O compositor Qwen local reutiliza as instruções de gênero e o contrato de arranjo do Maestro. Uma consulta textual autorizada ao Gemini Decision confere o plano. O YuE2 usa o arranjo para criar partitura ABC e áudio no ComfyUI dedicado. O ACE-Step 1.5 Turbo recebe a direção, o andamento e a letra pelo runtime local. O perfil aceita até 120 segundos, com mínimo de 6 para YuE2 e 10 para ACE-Step. O histórico reúne o player, o WAV estéreo para revisão e a composição do Qwen.

O adaptador localiza o Studio no checkout irmão `maestro/pemara/services/studio` ou em `ARTIFEX_MUSIC_STUDIO`. O checkpoint YuE2 fica em `models/checkpoints` do ComfyUI do ARTIFEX. O catálogo verifica o SHA-256, os nós, o compositor local e os arquivos do motor. [Checkpoint e licença do YuE2](https://huggingface.co/Comfy-Org/YuE2/blob/main/checkpoints/yue2_3b_int8_convrot.safetensors)


## Voz e locução

Sonus reúne **Texto para voz**, **Trocar voz de vídeo**, **Minhas vozes** e **Histórico**. O Drama 3 é o único motor de texto para voz e clonagem. O perfil `sonus_drama3_ptbr_v1` gera WAV mono PCM de 16 bits e 44,1 kHz a partir de até 600 caracteres. Narrador, Locutor, Voz grave e Entusiasmado são perfis de interpretação do mesmo motor. [Modelo Drama 3](https://huggingface.co/fishaudio/drama-3)

Para clonar a própria voz, o usuário importa ou seleciona um WAV ou MP3 de 1 a 60 segundos, informa a transcrição exata e autoriza seu uso no projeto. A referência passa a aparecer no roteiro. A opção de permitir também a troca de voz exige uma referência de até 30 segundos. Revogar encerra o vínculo ativo e remove sua referência e hash. O áudio original permanece na Biblioteca. Os vínculos do piloto aceitam a autorização declarada pelo titular da própria voz.

Em **Trocar voz de vídeo**, o usuário importa ou seleciona um MP4, WAV ou MP3 de até cinco minutos e escolhe uma faixa de áudio e uma voz autorizada. O Seed-VC reaproveita a fala e seu tempo. Quando solicitado, HTDemucs separa a fala e o worker recombina o fundo após a conversão. A prévia toca o vídeo original com a nova voz sincronizada e o download entrega o WAV de 44,1 kHz. O worker confere a contagem de amostras contra a duração do original antes de publicar.

O App Server encaminha a autorização do turno à fila via MCP. O worker verifica escopo e integridade das referências antes de rodar e publicar, e grava duração, SHA-256 e forma de onda. O Histórico mostra os jobs e os resultados. **Sonorizar vídeo** abre a montagem com trilhas de voz, música e efeitos. Na exportação a 24 fps, o posicionamento usa 2.000 amostras a 48 kHz por quadro. A criação nativa de efeitos segue indisponível.

O launcher aceita `-Drama3Source`, `-Drama3Models`, `-SeedVcAdapter`, `-SeedVcCli` e `-SeedVcModels`. Os caminhos são repassados ao backend e ao worker. O adaptador Seed-VC confere a revisão por hash dos módulos do Maestro usados no subprocesso. As licenças do modelo e dos componentes do runtime têm condições próprias, incluindo a restrição de uso do codec derivado de s2.cpp. [Aviso de licenças do runtime Drama 3](https://raw.githubusercontent.com/Eng-Ahmd/drama-3-windows/main/NOTICE.md)

## Escopo de produção e funções previstas

1. **Música:** instrumental / com letras; estilo, andamento opcional, idioma, duração-alvo, estrutura verso/refrão, voz masculina/feminina ou nenhuma, referências autorizadas.
2. **Narração:** texto, idioma pt-BR, voz escolhida, emoção, velocidade, pausas, biblioteca de vozes, formato de exportação.
3. **Clonar voz:** fornecer gravação do próprio usuário ou com consentimento verificável; cria perfil separado, não assume titularidade da voz só pelo arquivo.
4. **Converter voz:** arquivo de entrada + perfil autorizado; ajustar sem perda de timing na medida possível, declarar limitações.
5. **SFX:** ação, intensidade, duração, ambiente, variações; guardar efeitos no projeto.
6. **Sonorizar vídeo:** vídeo aprovado + trilha/ambiente/SFX, alinhamento por frame/timecode, exportação separando stems quando suportado.

## Motores

Adapter para motores de áudio locais compatíveis com GPU/CPU. Inventariar os já instalados antes de instalar novos (sem claims de compatibilidade por nome). Validar novos motores de voz, transcrição ou Foley **somente após validar licenças, versão e qualidade**. ElevenLabs/cloud só opt-in com aviso de custo e privacidade. Não incluir chaves ou endpoints cloud reais no frontend.

## Voz: consentimento e identidade

- Consentimento afirmativo para upload de voz; informação de finalidade, autorização e revogação.
- Marcar perfis de voz com `consentStatus`, `ownerReference`, `scope`, `createdAt`, `revokedAt`.
- Não gerar fala atribuída a pessoa real sem base legítima/consentimento; clone de terceiro com aviso e controles.
- Arquivos de voz podem ser sensíveis. Criptografia em repouso ou proteção do SO, exclusão efetiva e registros minimizados.
- Áudio de origem não é apagado sem ação específica do dono; cópias temporárias com retenção controlada.

## Sincronização

- Tempo de áudio e vídeo em unidades racionais ou inteiros (frames/sample count); nunca somar floats sem checagem.
- Export: normalização de loudness opcional, picos, fade, crossfade, voz em trilha dedicada, música ducking, codec AAC/WAV/FLAC.
- Separação por stems quando o engine suporta; sincronia temporal medida com ffprobe.

## Estado de capacidade

Se um engine de música suporta no máximo 30 s, o menu não oferece geração nativa de 3 min como se fosse direta; mostrar “montagem de trechos” com aviso. Não expor recursos inexistentes. Favor testar música instrumental, letra pt-BR, narração masculina, SFX curto e conversão de voz autorizada no piloto.
