# Fase 17 · Sugestão local de corte por oclusão

O ensaio de 29/11/2026 usou um MP4 H.264 sintético com áudio, 96 quadros a 48 fps e uma superfície clara que cobre e revela a imagem para a direita. O mesmo arquivo ocupou dois clipes de 48 quadros na timeline de 24 fps.

O analisador retornou `leftOutFrame=47`, `rightInFrame=2`, direção `direita` e cobertura estimada de 100% nesse exemplo. A última imagem de A corresponde ao quadro 46 da grade da montagem. O arquivo de prévia apresentou 48 quadros e duas trilhas, vídeo e áudio. A API preservou a revisão durante a análise e a prévia.

No Edge, o teste escolheu o par, abriu a prévia pelo marcador, reproduziu além da emenda, ajustou a entrada de B e aplicou a revisão 3. A posição inicial de B coincidiu com a nova saída de A. Os testes adicionais cobrem direções opostas, fade uniforme, plano estático, timestamps de um arquivo VFR aparado, escopo de projeto, limites de quadro e revisão obsoleta.

## Reprodução em ambiente de teste

```powershell
$env:PYTHONPATH = 'services/api'
python -m pytest -q services/api/tests/test_cut_suggestion.py
npm --prefix apps/web run lint
npm --prefix apps/web run build -- --outDir ../../storage/cut-test-dist
python scripts/test_web_windows.py --dist storage/cut-test-dist
python -m ruff check services/api scripts/test_web_windows.py tests
python scripts/consolidar_documentacao.py --check
python scripts/validar_blueprint.py
```

O teste de Edge usa armazenamento e portas temporárias. A qualificação cobre o comportamento técnico e os casos sintéticos descritos. O aceite artístico e a medição de precisão em takes de produção dependem de exemplos rotulados pelo editor.
