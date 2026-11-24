# PEMARA ARTIFEX — Kit de especificação para Inkling 2 Mini

**Data-base:** 24/11/2026 · **status:** projeto NOVO, independente do Maestro · **idioma:** pt-BR.

Este pacote é um **blueprint de engenharia**, com documentação, contratos e prompts graduais para o **Inkling 2 (preferencialmente Inkling 2 Mini local)** começar a desenvolver o produto. **Não é um programa pronto** e nenhum motor foi instalado, atualizado ou executado por este pacote.

## Missão

Criar o **PEMARA ARTIFEX**, um desktop Windows premium e local-first com três portas de entrada: **Cinema (vídeo), Imago (foto) e Sonus (áudio)**, mais **Forma (biblioteca de personagens/cenários/LoRAs)**, **Projetos (roteiro → episódio → cena → take → versão → montagem)** e **Codex (copiloto com MCP)**. Uso simples por botões; ajustes técnicos ficam em “Avançado”. A geração roda nos motores locais compatíveis via ComfyUI/worker; o app nunca promete recursos que o modelo não suporta.

## Como usar — muito importante

1. Descompacte em uma pasta nova, de preferência `E:\Pemara\artifex` (caminho configurável). **Não descompacte sobre `E:\Pemara\maestro`**.
2. Abra `00_COMECE_AQUI_INKLING_2.md`.
3. Dê ao Inkling 2 Mini o arquivo `PROMPT_MESTRE_INKLING_2.txt` e acesso somente à pasta de trabalho do ARTIFEX; leia `AGENTS.md`.
4. O Inkling deve fazer **apenas Fase 00** antes da Fase 01. Cada fase tem um prompt em `prompts/` e critérios de aceite em `docs/12_TESTES_ACEITE.md`.
5. `scripts/baixar_referencias.ps1` baixa os repositórios de estudo **em diretório separado**, nos commits fixados. NÃO instala dependências dos projetos nem baixa pesos.
6. A documentação é a fonte da verdade; quando houver dúvida, o Inkling escreve uma decisão em `docs/decisoes/` e segue com uma escolha reversível.

**Também disponível:** `DOCUMENTACAO_UNIFICADA.md` agrega os textos técnicos num único arquivo para agentes que não conseguem percorrer pastas.

## Leitura por prioridade

- `00_COMECE_AQUI_INKLING_2.md`: como começar, restrições e primeira entrega.
- `PROMPT_MESTRE_INKLING_2.txt`: texto pronto para colar na IA local.
- `AGENTS.md`: regras permanentes para Inkling e para revisão futura com Codex.
- `docs/01_PRODUTO_E_ESCOPO.md`: objetivos, MVP e fora de escopo.
- `docs/02_ARQUITETURA.md` e `docs/04_API_E_CONTRATOS.md`: interfaces e limites.
- `docs/03_UX_E_DESIGN_SYSTEM.md`: identidade visual e telas.
- `docs/05_DADOS_E_PROJETOS.md`: entidades, continuidade e versões.
- `docs/06_MOTORES_PERFIS_LORAS.md`: capacidade real por modelo.
- `docs/07_CINEMA_E_CONTINUIDADE.md`, `docs/08_SONUS_AUDIO.md`, `docs/09_CODEX_MCP.md`.
- `docs/10_OPEN_SOURCE_REFERENCIAS.md`: IV Studio, OpenField, InvokeAI e ferramentas.
- `docs/11_SEGURANCA_LICENCAS.md`, `docs/12_TESTES_ACEITE.md`, `docs/13_ROADMAP_E_TAREFAS.md`, `docs/14_GPU_E_OPERACAO.md`, `docs/15_MIGRACAO_MAESTRO.md`, `docs/16_COMPONENTES_E_ESTADOS_UI.md`.
- `contracts/`: schemas JSON para orientar a API e testes.
- `design/previa_referencia.png`: **referência aprovada** de densidade visual; corrigir conteúdo fictício e não replicar logotipos sem revisão.

## Arquitetura-alvo

`Tauri 2/Rust (shell Windows) → React/TypeScript (UI) → API local Python/FastAPI (domínio) → fila/jobs → adapters → ComfyUI/FFmpeg/áudio`, com **MCP ARTIFEX** acessado pelo Codex App Server. O Codex é **opcional**, jamais um gargalo para apertar “Gerar”.

## Definição de pronto MVP

Com modelos simulados de forma explicitamente identificada ou reais (conforme disponibilidade): criar projeto, salvar personagens/referências, exibir motores/LoRAs elegíveis, preencher pedido de foto/vídeo/áudio, enfileirar, acompanhar status, reabrir biblioteca, versionar take, montar uma timeline de vídeo+áudio e exportar um MP4 de **mídias reais de entrada** com FFmpeg. **Sem gerar arquivos falsos marcados como resultados reais.**

## Notas importantes

- A renderização GPU só será habilitada após `preflight`, modelo compatível, autorização e testes de integração. O H3 existente do Maestro NÃO será modificado.
- A arte aprovada mostra azul-marinho `#12355B`, laranja neon `#FF6A00`, branco `#FFFFFF`; interface enxuta com sidebar, três módulos, projetos recentes e painel de criação contextual.
- Inkling 2 Mini e H3 podem disputar a mesma VRAM. Não iniciar inferência simultânea sem teste de capacidade; não matar processos por PID genérico.
- Fontes da comunidade têm licenças e dependências próprias; consulte o inventário em `references/open_source_lock.json`.
