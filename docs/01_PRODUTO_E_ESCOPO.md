# 01 — Visão de produto, UX e escopo

## Proposta

PEMARA ARTIFEX é uma plataforma de produção criativa local-first para pessoas que **não precisam aprender IA técnica**. O cliente escolhe “vídeo”, “foto” ou “áudio”; escolhe estilo, qualidade, formato, duração e motor (Auto ou explícito); insere prompt e referências; gera e salva dentro de um projeto. Qualquer resultado pode se tornar referência, take, personagem, elemento de timeline ou versão derivada.

## Público

- Iniciante: nenhum conceito de checkpoint/steps/CFG/node é necessário.
- Criador intermediário: presets cinematográficos e estilos, referências, perfis e retakes.
- Avançado: motor específico, LoRAs compatíveis, força, seed, steps, VAE/workflow qualificados, relatórios e export.

## Navegação principal

- **Início:** três caminhos Cinema, Imago, Sonus; últimos projetos; painel Nova criação contextual.
- **Projetos:** busca, abrir, duplicar, arquivar; dentro: episódios, cenas, takes, personagens, mídia, montagem.
- **Biblioteca:** imagens, vídeos, músicas, áudios, referências, versões, filtros, tags, proveniência.
- **Modelos:** instalado/compatível/offline, família, capacidades e espaço; instalação só com permissão.
- **Perfis:** estilo visual, cinematografia, movimento, identidade, acabamento, LoRAs.
- **Recursos:** filas, GPU, histórico técnico, suporte e diagnóstico; sem métricas invadindo a Home.
- **Codex:** painel/chat opcional lateral ou por atalho, com contexto do projeto/take.

## Funcionalidades do MVP 1 (obrigatórias)

1. Criar/abrir/renomear projeto e preservar estado no disco.
2. Nova criação por três caminhos com parâmetros claros e validação por capacidades.
3. Biblioteca de assets e referências com thumbnails, hash, versões, tags e origem.
4. Um adaptador ComfyUI (sem modificar runtime) para geração de imagem e/ou vídeo quando qualificado; simulação só em fixture de teste, explicitamente marcada.
5. Som: pelo menos um adaptador de transcrição/voz ou efeito local após qualificação; placeholder sem ação falsa antes disso.
6. Visualizador, comparação lado a lado, aprovar/rejeitar, enviar mídia à timeline.
7. Timeline com vídeo/voz/música/SFX e exportação confiável via FFmpeg, começando simples.
8. MCP mínimo com ferramentas seguras list/read, e criação de propostas; Codex opcional.
9. Catálogo de perfis e LoRAs com compatibilidade baseada em dados, não em heurística apenas nominal.
10. Modo Simples/Avançado e estados honestos (indisponível, instalável, bloqueado, pronto).

## Depois do MVP (não bloquear a primeira versão)

- Camera stage 3D, motion transfer sofisticado, reconstrução 3D, retake por máscara temporal, treinamentos de LoRA, cloud, múltiplos usuários, colaboração em rede, HDR, masterização complexa, escalonamento multi-GPU.
- Primeiro inserir contratos/interfaces para estas possibilidades, não seus implementations.

## Fora de escopo expresso na Fase 00

- Render real, instalação de pesos, migração de banco Maestro, auto-edição do Codex, publicação web pública, billing e assinatura, troca de senha do Maestro, controle de processos desconhecidos.

## Objetivos de aceitação

- Usuário inicia nova criação em até três decisões principais após escolher módulo.
- Abre um projeto e encontra os mesmos takes e configurações ao reiniciar.
- Tarefas com falha mostram erro/como corrigir; não retornam "sucesso" com vídeo inexistente.
- Alterações não destrutivas mantêm original.
- Qualidade e durações são apenas ofertas quando suportadas por engine e orçamento da GPU.
