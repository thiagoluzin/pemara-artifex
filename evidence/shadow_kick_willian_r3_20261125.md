# Shadow Kick Willian R3

Edição do take `5c04211f-e3b5-4085-9751-f5c446484d3d` no projeto `5e2da040-2087-4d0d-8e42-ca97135c5c30`.

- Origem R2 `0077283b-902c-4edb-9c7d-3911493d1e66`, SHA-256 `e82bf4815b809d29cb097c92fa6aedeeb9af994e978c145cd9ab5599d4bff2b9`.
- R3 `1ed1cb8f-604b-4eba-86be-18cf5383c32b`, asset `e1f1c5a2-91ea-4b29-9307-8757de3e5014`, SHA-256 `ab7796b01476fa8aa4aba612ec556b50a9b825aaa4345ec91b0531820f03e550`. Estado `PENDING`, confirmado no painel Cinema por API.
- `content_kind=live_action`, 1088 × 608, 124 quadros a 24 fps, 5,17 s. Trecho de reação reenquadrado com Lanczos e codificação H.264 NVENC. O som vem do estéreo de origem e foi remontado para sincronizar o impacto único com o novo corte.
- Quadros R3 0–42 usam R2 0–36, com aceleração do primeiro chute e atenuação localizada do verde. O quadro R3 43 corta para o desequilíbrio de Scorpion a partir do quadro R2 86. O plano aberto retorna no quadro R3 63, a partir do quadro R2 101.
- Conferência local da sequência por folha de contato. A reação apresenta perda de eixo, braços abertos e transferência de peso. Johnny, figurinos e máscara aparecem a partir do próprio material R2. O Decision foi consultado para a escolha da abordagem com uma descrição textual.
- `ffprobe` confirmou dimensões, cadência, contagem de quadros e áudio estéreo de 32 kHz. `ffmpeg -v error -xerror` decodificou o arquivo completo. A prévia da API reproduziu o SHA-256 do arquivo registrado.

Detalhes dos cortes e recibos na pasta local `storage/omni_action_ab_20261125/willian_r3`.
