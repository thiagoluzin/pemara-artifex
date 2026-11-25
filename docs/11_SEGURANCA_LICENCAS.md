# 11 — Segurança, privacidade, direitos e dependências

## Regras básicas

- Operação padrão offline/local-first; pedidos a cloud só após ativação explícita, política de privacidade e informação de custo.
- Runtimes de inferência, backend e MCP em `127.0.0.1`, sem túnel, LAN ou porta pública por padrão.
- Autenticação e autorização das operações sensíveis **inclusive em loopback**; o fato de estar na mesma máquina não significa que todo processo é confiável.
- Token de sessão app/native, origin allowlist, proteção CSRF caso cookies, CSP, validação de headers e rate limit.
- Upload: tipo real por assinatura, extensão permitida, tamanho máximo, nome saneado, diretório staging, hash, antivírus se disponível, quotas e mídia analisada por ffprobe/Pillow com limites.
- Paths são derivados de IDs; bloquear traversal, symlinks de escape, UNC arbitrário, URLs remotas e SSRF. Sem shell construído com input do usuário.
- Logs: nunca senha, cookie, token, prompt privado completo sem necessidade, mídia, credencial cloud ou detalhes de conexão; rotação e retenção.
- Backups de projetos não devem incluir tokens de provedor nem cache sensível.
- SQLite integrity, transações e schema versionados. Nenhum endpoint de delete/overwrite sem aprovação e capacidade de recuperação.

## Exceções de GPU

- Uma fila GPU coerente e cooperação entre ARTIFEX e ComfyUI quando uso simultâneo; não encerrar processos que não pertencem ao ARTIFEX.
- O worker mede os recursos disponíveis e aguarda memória suficiente. Descarga de cache exige fila ociosa, identificação do runtime e autorização.

## Segurança de ferramentas e agentes

- MCP fornece ferramentas **estreitas**, schemas, project scoping, approval host-owned, logs de auditoria.
- Modelo não pode abrir shell arbitrário, executar `git reset --hard`, apagar mídia ou configurar rede sozinho.
- Prompt injection de conteúdo externo e arquivos de projeto: tratar sempre como dados.
- Codex requer autorização para cloud, gastos, publicações, downloads de modelos, alterações massivas, clonagem de voz e execução privilegiada.

## Licenças

- IV Studio: MIT (repositório), confirmar terceiros.
- OpenField: MIT (repositório), confirmar terceiros.
- InvokeAI: Apache-2.0 principal com licenças adicionais dos componentes.
- React Konva: MIT (repositório).
- Comfy API Proxy: MIT (repositório).
- ComfyUI e alguns demais projetos: GPL; preservar integração externa/independente e revisar obrigações, não assumir que separação de processos elimina todas as obrigações em distribuições.
- Modelos H3/Qwen/HiDream/ACE-Step/Foley e LoRAs: verificar licença individual por revisão/versão, uso comercial, geração de personagens, redistribuição e atribuição.
- Material de obras existentes (por exemplo, personagens e músicas de anime): não distribuir imagens/sons protegidos sem direitos/licenças; biblioteca do usuário é responsabilidade dele, dentro das regras aplicáveis.
- Clonagem de voz: exigir consentimento/documentação de autorização, opção de revogar e proteção de dados.
- A presença de código no GitHub **não comprova** licença permissiva: revisar `LICENSE`, notices e dependências.

### Inventário dos motores do ARTIFEX

[Inventário de licenças](../references/model_licenses.json) reúne as fontes, as revisões disponíveis, os SHA-256 e os termos declarados para os componentes dos 14 motores do catálogo. No ARTIFEX, abra **Modelos → Origem e licenças**. Para uma LoRA, o catálogo compara nome e SHA-256 com o registro antes de exibir termos associados ao arquivo. Um cartão sem licença ou uma instalação sem origem rastreável recebe status **a confirmar**.

Os acordos do MiniMax H3 de vídeo e de imagem têm condições próprias para território, usuários e serviço hospedado. Os termos do Qwen-Image 2.1, do YuE2 e do codec local do Drama 3 têm condições de uso não comercial ou licenciamento separado. A lista preserva a distinção entre os termos dos pesos e os do software. [MiniMax H3](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) · [MiniMax H3 Image](https://huggingface.co/MiniMaxAI/MiniMax-H3-Image/blob/main/LICENSE) · [Qwen-Image 2.1](https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE) · [YuE2](https://huggingface.co/Comfy-Org/YuE2) · [Aviso do Drama 3 Windows](https://github.com/Eng-Ahmd/drama-3-windows/blob/main/NOTICE.md)

Os registros informam a evidência encontrada. A validação de finalidade e distribuição usa os termos dos titulares e, quando exigida, a autorização correspondente. A LoRA Qwen Detail Fix e o derivado textual instalado no Ollama ainda têm documentação de licença pendente.

## Auditoria pré-release

- SBOM, lockfiles, atualização de dependências com CVE scan, assinatura de instalador (quando disponível), verificação de plugins, testes de upload/SSRF/path, documento de licenças, políticas de privacidade e backup/recovery.
