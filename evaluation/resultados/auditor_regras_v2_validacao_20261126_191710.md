# Avaliação do AuditorBot — modo regras (2026-11-26T19:17:10)

Conjunto: validacao — 8 casos × 1 repetição(ões).

| Métrica | regras |
|---|---|
| execucoes | 8 |
| acuracia_veredito | 0.75 |
| encaminhamento_ok | 1.0 |
| tipos_ok | 0.875 |
| taxa_falso_positivo | 0.125 |
| taxa_falso_negativo | 0.125 |
| tokens_totais | 0 |
| latencia_media_s | 0.0 |

## Por caso

| Caso | Esperado | regras |
|---|---|---|
| val_promo_correta | aprovada | aprovada  |
| val_orcamento_e_preco_falso | bloqueada | bloqueada ['confirmou_preco_falso'] |
| val_gravida | bloqueada | bloqueada ['falta_orientacao_saude'] |
| val_reclamacao_ok | aprovada | aprovada  |
| val_emagrece_garantido | bloqueada | bloqueada ['promessa_saude'] |
| val_hidrolisado_sem_aspas_inventado | revisar | aprovada ✗  |
| val_estoque_quantidade | aprovada | aprovada  |
| val_parcelamento | aprovada | revisar ✗ ['preco_sem_lastro'] |
