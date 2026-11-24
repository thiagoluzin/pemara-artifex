# 08 — SONUS: geração de música, vozes e efeitos

## Perfil local entregue na Fase 05

Sonus abre na narração em português brasileiro. O perfil `sonus_narration_ptbr_v1` usa a voz instalada escolhida pelo usuário, com até 600 caracteres por pedido. O resultado é WAV mono PCM de 16 bits, com duração natural. **Avançado** oferece velocidade entre 0,75 e 1,25. A lista de vozes e o estado da fila são consultados no host. [Síntese de fala do Windows](https://learn.microsoft.com/en-us/uwp/api/windows.media.speechsynthesis.speechsynthesizer)

O botão **Gerar narração** confirma um pedido para o projeto selecionado. O App Server recebe a instrução de enfileirar e a autorização do turno. O texto exato é armazenado na fila local e entregue ao Windows por um processo separado. O worker verifica amostras, duração e SHA-256 antes de registrar o WAV. O histórico mostra player, forma de onda, recibo e download. A Biblioteca abre o arquivo registrado no projeto.

**Sonorizar vídeo** abre a montagem com trilhas separadas de voz, música e efeitos. O exportador posiciona o áudio por quadros usando 2.000 amostras a 48 kHz por quadro de 24 fps. Música, efeitos sonoros, clonagem e conversão exibem estado indisponível até qualificação de motores próprios.

Clonagem e conversão permitem registrar consentimento para a própria voz, usando um arquivo já presente na Biblioteca do projeto e uma finalidade por autorização. Revogar encerra o vínculo e retira a referência e o hash do registro ativo. O arquivo originalmente importado permanece na Biblioteca. O registro do piloto se baseia na declaração afirmativa do proprietário da voz. Referências de terceiros exigem uma futura integração com evidência verificável.

O adaptador usa o componente WinRT instalado e as vozes assinadas do Windows. O repositório entrega o código da ponte local e depende do Windows para a distribuição das vozes. O perfil técnico foi ensaiado com as vozes Microsoft Daniel e Microsoft Maria, consultadas no catálogo do sistema. [Documentação do componente](https://learn.microsoft.com/en-us/uwp/api/windows.media.speechsynthesis.speechsynthesizer)

## Submódulos

1. **Música:** instrumental / com letras; estilo, andamento opcional, idioma, duração-alvo, estrutura verso/refrão, voz masculina/feminina ou nenhuma, referências autorizadas.
2. **Narração:** texto, idioma pt-BR, voz escolhida, emoção, velocidade, pausas, biblioteca de vozes, formato de exportação.
3. **Clonar voz:** fornecer gravação do próprio usuário ou com consentimento verificável; cria perfil separado, não assume titularidade da voz só pelo arquivo.
4. **Converter voz:** arquivo de entrada + perfil autorizado; ajustar sem perda de timing na medida possível, declarar limitações.
5. **SFX:** ação, intensidade, duração, ambiente, variações; guardar efeitos no projeto.
6. **Sonorizar vídeo:** vídeo aprovado + trilha/ambiente/SFX, alinhamento por frame/timecode, exportação separando stems quando suportado.

## Motores

Adapter para motores de áudio locais compatíveis com GPU/CPU. Inventariar os já instalados antes de instalar novos (sem claims de compatibilidade por nome). Para piloto, considerar ACE-Step para música, engines TTS/STT instalados e Foley local, **somente após validar licenças, versão e qualidade**. ElevenLabs/cloud só opt-in com aviso de custo e privacidade. Não incluir chaves ou endpoints cloud reais no frontend.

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
