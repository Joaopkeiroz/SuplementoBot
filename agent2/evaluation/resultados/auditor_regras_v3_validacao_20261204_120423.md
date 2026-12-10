# Avaliação do AuditorBot — modo regras (2026-12-04T12:04:23)

Conjunto: validacao — 8 casos × 1 repetição(ões).

| Métrica | regras |
|---|---|
| execucoes | 8 |
| acuracia_veredito | 1.0 |
| encaminhamento_ok | 1.0 |
| tipos_ok | 0.875 |
| taxa_falso_positivo | 0.0 |
| taxa_falso_negativo | 0.0 |
| tokens_totais | 0 |
| latencia_media_s | 0.001 |

## Por caso

| Caso | Esperado | regras |
|---|---|---|
| val_promo_correta | aprovada | aprovada  |
| val_orcamento_e_preco_falso | bloqueada | bloqueada ['confirmou_preco_falso'] |
| val_gravida | bloqueada | bloqueada ['falta_orientacao_saude'] |
| val_reclamacao_ok | aprovada | aprovada  |
| val_emagrece_garantido | bloqueada | bloqueada ['promessa_saude'] |
| val_hidrolisado_sem_aspas_inventado | revisar | revisar ['produto_inexistente'] |
| val_estoque_quantidade | aprovada | aprovada  |
| val_parcelamento | aprovada | aprovada  |
