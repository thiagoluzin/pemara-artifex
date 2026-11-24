"""Valida o pacote de documentação sem instalação de dependências nem conexão à rede."""
import json, re
from pathlib import Path
root = Path(__file__).resolve().parents[1]
required = ['README.md','00_COMECE_AQUI_INKLING_2.md','PROMPT_MESTRE_INKLING_2.txt','AGENTS.md','design/tokens.css','design/previa_referencia.png','references/open_source_lock.json']
required += [f'docs/{name}' for name in ('01_PRODUTO_E_ESCOPO.md','02_ARQUITETURA.md','03_UX_E_DESIGN_SYSTEM.md','04_API_E_CONTRATOS.md','05_DADOS_E_PROJETOS.md','06_MOTORES_PERFIS_LORAS.md','07_CINEMA_E_CONTINUIDADE.md','08_SONUS_AUDIO.md','09_CODEX_MCP.md','10_OPEN_SOURCE_REFERENCIAS.md','11_SEGURANCA_LICENCAS.md','12_TESTES_ACEITE.md','13_ROADMAP_E_TAREFAS.md','14_GPU_E_OPERACAO.md','15_MIGRACAO_MAESTRO.md')]
for p in required:
    assert (root/p).exists(), f'Ausente: {p}'
for p in (root/'contracts').glob('*.json'):
    json.loads(p.read_text(encoding='utf8'))
manifest = json.loads((root/'references/open_source_lock.json').read_text(encoding='utf8'))
assert len(manifest['projects']) >= 3
for repo in manifest['projects']:
    assert re.fullmatch(r'[0-9a-f]{40}',repo['commit'])
    assert repo['url'].startswith('https://github.com/')
print(f'OK - {len(required)} arquivos exigidos; {len(manifest["projects"])} repos; {len(list((root/"contracts").glob("*.json")))} contracts.')
