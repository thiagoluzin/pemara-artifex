# 01 — Visão de produto, UX e escopo

## Proposta

PEMARA ARTIFEX é uma plataforma de produção criativa local-first. O usuário descreve em suas palavras o vídeo, a imagem ou o áudio que quer criar. O Codex recebe o pedido com o contexto do projeto e coordena as ferramentas que produzem e salvam o resultado. Cinema, Imago, Sonus e Musica têm telas próprias. Parâmetros técnicos ficam em **Avançado**. Qualquer resultado pode se tornar referência, take, personagem, elemento de timeline ou versão derivada.

## Público

- Iniciante: nenhum conceito de checkpoint/steps/CFG/node é necessário.
- Criador intermediário: presets cinematográficos e estilos, referências, perfis e retakes.
- Avançado: motor específico, LoRAs compatíveis, força, seed, steps, VAE/workflow qualificados, relatórios e export.

## Navegação principal

- **Início:** Cinema, Imago, Sonus e Musica, conversa recolhida e projetos recentes. A Galeria avulsa guarda criações feitas sem projeto.
- **Projetos:** busca, abrir, duplicar e arquivar. Cada projeto reúne episódios, cenas, takes, personagens, mídia, montagem e a aba **Continuação e edição**.
- **Biblioteca:** imagens, vídeos, músicas, áudios, referências, versões, filtros, tags, proveniência.
- **Modelos:** instalado/compatível/offline, família, capacidades e espaço; instalação só com permissão.
- **Perfis:** estilo visual, cinematografia, movimento, identidade, acabamento, LoRAs.
- **Recursos:** filas, GPU, histórico técnico, suporte e diagnóstico; sem métricas invadindo a Home.
- **Codex:** conversa na Home e na aba Continuação e edição, com contexto de projeto, cena, take ou montagem.

## Funcionalidades do MVP 1 (obrigatórias)

1. Criar/abrir/renomear projeto e preservar estado no disco.
2. Nova criação pelos quatro módulos com parâmetros claros e validação por capacidades.
3. Biblioteca de assets e referências com thumbnails, hash, versões, tags e origem.
4. Um adaptador ComfyUI (sem modificar runtime) para geração de imagem e/ou vídeo quando qualificado; simulação só em fixture de teste, explicitamente marcada.
5. Som: pelo menos um adaptador de transcrição/voz ou efeito local após qualificação; placeholder sem ação falsa antes disso.
6. Visualizador, comparação lado a lado, aprovar/rejeitar, enviar mídia à timeline.
7. Timeline com vídeo/voz/música/SFX e exportação confiável via FFmpeg, começando simples.
8. Encaminhar pedidos em linguagem natural ao Codex via App Server. Usar MCP ARTIFEX para consultar contexto, preparar geração e executar edições autorizadas em revisões da timeline.
9. Catálogo de perfis e LoRAs com compatibilidade baseada em dados, não em heurística apenas nominal.
10. Modo Simples/Avançado e estados honestos (indisponível, instalável, bloqueado, pronto).

## Depois do MVP (não bloquear a primeira versão)

- Planejamento de câmera 3D por cena com prévia de enquadramento, entregue na [Fase 11](../evidence/fase_11.md). A aplicação de uma trajetória física à geração depende da qualificação do motor.
- Motion transfer sofisticado, reconstrução 3D, retake por máscara temporal, treinamentos de LoRA, cloud, múltiplos usuários, colaboração em rede, HDR, masterização complexa e escalonamento multi-GPU. Começar pelos contratos e interfaces dessas capacidades.

## Fora de escopo expresso na Fase 00

- Render real, instalação de pesos, migração de banco Maestro, auto-edição do Codex, publicação web pública, billing e assinatura, troca de senha do Maestro, controle de processos desconhecidos.

## Objetivos de aceitação

- Usuário inicia nova criação descrevendo o pedido em um único campo. O Codex solicita dados adicionais quando forem necessários para executar.
- Abre um projeto e encontra os mesmos takes e configurações ao reiniciar.
- Tarefas com falha mostram erro/como corrigir; não retornam "sucesso" com vídeo inexistente.
- Alterações não destrutivas mantêm original.
- Qualidade e durações são apenas ofertas quando suportadas por engine e orçamento da GPU.
