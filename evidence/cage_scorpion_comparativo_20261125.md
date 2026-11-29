# Cage × Scorpion — comparação em Cinema

Em 25/11/2026, o teste usou duas âncoras novas de 2560 × 1440 criadas com H3 Image no runtime dedicado do ARTIFEX. Na abertura, a correção da máscara alterou 90.425 pixels confinados à cabeça de Scorpion. Os pixels de Johnny e do restante do quadro conferem com a nova âncora de origem. As imagens estão registradas no mesmo projeto para a cena **Floresta ao amanhecer · comparativo Omni e Singularity**. [Projeto no ARTIFEX](https://artifex.pemaratech.com.br/#projetos/5e2da040-2087-4d0d-8e42-ca97135c5c30)

Classificação live action. Cada grupo usa a mesma imagem, prompt, seed, 1088 × 608, 124 quadros a 24 fps, SageAttention, Spectrum e áudio nativo. O Singularity V2 Pruned INT8 veio da revisão `baa9498dc89231cc1577482ad329c8f39d5ca7d6`, 20.967.647.456 bytes, SHA-256 `d7637c2c35cd30facd9e93778c491f6d82f91c4a441aecbdb4c384a62a5f3d9f`. O Omni Willian aplica o LoRA `noadaln` a 1,0. [Fonte do Singularity](https://huggingface.co/WarmBloodAban/Minimax-h3_Singularity/blob/baa9498dc89231cc1577482ad329c8f39d5ca7d6/Minimax-h3_Singularity_ref2va_v2_pruned_int8.safetensors)

## Revisão técnica

| Take | Motor | Tempo observado | Pico VRAM total | Pico RAM total | Versão no ARTIFEX |
|---|---|---:|---:|---:|---|
| Chute R1 | Omni padrão | 106.34 s | 26.8 GiB | 68.9 GiB | `04ab7e67-fe7e-436d-a4c0-68d4b9d6e090` |
| Chute R1 | Omni Willian | 55.64 s | 27.2 GiB | 69.7 GiB | `010f3b03-611f-442d-820c-09084ab115f2` |
| Chute R1 | Singularity V2 | 80.50 s | 26.3 GiB | 65.2 GiB | `7d0de14e-9147-417a-9e04-6343e682f8b3` |
| Chute R1 | Singularity V2 8 + 4 | 27.88 s | 26.3 GiB | 46.8 GiB | `aa092b19-a864-452b-bea0-b9012316bce6` |
| Chute R2 | Omni padrão | 47.11 s | 26.9 GiB | 67.1 GiB | `db1ab338-8561-4f54-9417-ef333cdecc15` |
| Chute R2 | Omni Willian | 86.20 s | 28.6 GiB | 69.3 GiB | `0077283b-902c-4edb-9c7d-3911493d1e66` |
| Chute R2 | Singularity V2 | 60.22 s | 26.5 GiB | 59.1 GiB | `1f22a4eb-33fb-43f1-b5b8-b820479fdf11` |
| Desfecho | Omni padrão | 63.95 s | 27.4 GiB | 63.1 GiB | `da0f393e-1e5e-4e84-bee6-b32da7805d9f` |
| Desfecho | Omni Willian | 48.62 s | 27.5 GiB | 67.6 GiB | `bb354ef9-d442-4292-83cc-df192c6c81d8` |
| Desfecho | Singularity V2 | 70.17 s | 28.7 GiB | 69.2 GiB | `78dbfaf1-aca0-4b0e-8f5c-2f531a68ef9c` |

As versões foram baixadas pela API local durante o registro para confirmar os hashes. Todos os MP4s passaram por decodificação integral com áudio. As medições incluem estados distintos de cache, então os tempos observados descrevem estes jobs. As fichas de visita do MCP, hashes, grafos, evidências por quadro e amostras de recursos estão em [storage/omni_action_ab_20261125](../storage/omni_action_ab_20261125/).

## Observações nas sequências de quadros

- **Chute R1.** Os três modelos trocaram ou confundiram o papel dos personagens. O refinamento de 4 passos no Singularity com denoise 0,35 preservou o erro de movimento.
- **Chute R2.** A instrução explícita fixou Johnny como o autor do chute nos três fluxos. O Omni padrão produziu menor deslocamento de Scorpion. A versão Willian conservou melhor a fotografia e tornou o desequilíbrio mais legível. O Singularity produziu o maior recuo, com repetição do chute, fumaça verde mais extensa e alteração maior do ambiente.
- **Desfecho.** As versões usam contraluz, efeito vermelho e a queda de Scorpion como encenação fantástica. O Omni padrão entregou a queda mais limpa no conjunto considerado. O Omni Willian introduziu um objeto que não fazia parte da direção. O Singularity fechou o plano e escureceu os dois intérpretes, o que reduziu a legibilidade. A separação gráfica do torso não faz parte destes candidatos.
- O Omni Willian R2 é o candidato sugerido para rever primeiro o chute. Ainda há prolongamento do gesto e do efeito verde. A recomendação compara estes takes para revisão do proprietário.
