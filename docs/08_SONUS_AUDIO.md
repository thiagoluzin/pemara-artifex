# 08 — SONUS: geração de música, vozes e efeitos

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
