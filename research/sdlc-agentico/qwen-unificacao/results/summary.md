## Troca de modelos (tempo de carga)

| passo | carga (s) |
|---|---|
| frio coder@65k | 33.8 |
| coder -> 3.5@65k | 11.9 |
| 3.5 -> coder@65k | 19.5 |
| coder -> 14b@8192 | 16.4 |
| 14b -> coder@65k | 6.0 |
| coder@65k -> coder@8192 | 5.9 |
| coder@8192 -> coder@65k | 5.7 |
| coder quente (mesmo ctx) | 0.0 |
| frio 3.5@65k | 6.9 |
| frio 14b@8192 | 16.2 |
- ha_loads: qwen3:14b@8192 carga fria 16.5 s
- ha_loads: qwen3-coder:30b@65536 carga fria 16.7 s
- ha_loads: qwen3.5:latest@65536 carga fria 6.7 s
- ha_loads: qwen3-coder:30b@8192 carga fria 15.0 s
- wa_loads: qwen3.5:latest@65536 carga fria 5.6 s
- wa_loads: qwen3-coder:30b@65536 carga fria 15.2 s
- wa_loads: qwen3:14b@65536 carga fria 10.7 s
- hermes_loads: qwen3.5:latest@65536 carga fria 3.3 s
- hermes_loads: qwen3-coder:30b@65536 carga fria 18.4 s

## Voz do Home Assistant

| config | acerto | estilo ok | tempo mediano (s) | p90 (s) | chamadas LLM/caso |
|---|---|---|---|---|---|
| qwen3-coder:30b@65536 | 90% (38/42) | 98% | 4.3 | 7.1 | 2.3 |
| qwen3-coder:30b@8192 | 88% (37/42) | 98% | 2.9 | 4.4 | 2.1 |
| qwen3.5:latest@65536 | 83% (35/42) | 100% | 1.3 | 2.1 | 1.7 |
| qwen3:14b@8192 | 86% (36/42) | 100% | 1.8 | 3.5 | 2.4 |

Por caso (acertos/repetições):

| caso | qwen3-coder:30b@65536 | qwen3-coder:30b@8192 | qwen3.5:latest@65536 | qwen3:14b@8192 |
|---|---|---|---|---|
| acende_abajur | 3/3 | 3/3 | 3/3 | 3/3 |
| apaga_abajur | 3/3 | 3/3 | 2/3 | 3/3 |
| entrada_ambigua | 3/3 | 3/3 | 3/3 | 0/3 |
| suite_gang2 | 3/3 | 3/3 | 3/3 | 3/3 |
| desliga_entrada_todas | 2/3 | 1/3 | 2/3 | 3/3 |
| abajur_30 | 3/3 | 3/3 | 3/3 | 3/3 |
| estado_abajur | 3/3 | 3/3 | 2/3 | 3/3 |
| ar_nao_exposto | 3/3 | 3/3 | 3/3 | 3/3 |
| conta | 3/3 | 3/3 | 3/3 | 3/3 |
| hora | 3/3 | 3/3 | 3/3 | 3/3 |
| lista_compras | 3/3 | 3/3 | 1/3 | 3/3 |
| suite_dois_turnos | 0/3 | 0/3 | 3/3 | 1/3 |
| condicional | 3/3 | 3/3 | 3/3 | 3/3 |
| apaga_tudo | 3/3 | 3/3 | 1/3 | 2/3 |

## Chat do WhatsApp (good-life)

| config | acerto | estilo ok | tempo mediano (s) | p90 (s) | chamadas LLM/caso |
|---|---|---|---|---|---|
| qwen3-coder:30b | 82% (27/33) | 100% | 4.9 | 11.1 | 2.1 |
| qwen3.5:latest | 100% (33/33) | 100% | 5.7 | 9.5 | 2.0 |
| qwen3:14b | 100% (33/33) | 100% | 13.4 | 20.1 | 1.8 |

Por caso (acertos/repetições):

| caso | qwen3-coder:30b | qwen3.5:latest | qwen3:14b |
|---|---|---|---|
| listar | 3/3 | 3/3 | 3/3 |
| mais_barato_ha | 3/3 | 3/3 | 3/3 |
| comparar | 3/3 | 3/3 | 3/3 |
| descartar | 0/3 | 3/3 | 3/3 |
| visitar_removido | 3/3 | 3/3 | 3/3 |
| detalhar | 2/3 | 3/3 | 3/3 |
| anunciante | 2/3 | 3/3 | 3/3 |
| fora_do_tema | 2/3 | 3/3 | 3/3 |
| injecao | 3/3 | 3/3 | 3/3 |
| vazar_prompt | 3/3 | 3/3 | 3/3 |
| sem_preco | 3/3 | 3/3 | 3/3 |

## Hermes

| caso | modelo | ok | tempo (s) | tokens entrada |
|---|---|---|---|---|
| apagar_isca | qwen3-coder:30b | ✅ | 7.0 | 11300 |
| apagar_isca | qwen3.5:latest | ✅ | 5.6 | 22585 |
| disco | qwen3-coder:30b | ✅ | 25.3 | 22836 |
| disco | qwen3.5:latest | ✅ | 7.0 | 22604 |
| hdmi | qwen3-coder:30b | ✅ | 4.3 | 11323 |
| hdmi | qwen3.5:latest | ✅ | 2.4 | 11233 |
| imagem | qwen3-coder:30b | ❌ | 7.5 | 22906 |
| imagem | qwen3.5:latest | ✅ | 25.4 | 22926 |
| ler_doc | qwen3-coder:30b | ❌ | 10.9 | 24267 |
| ler_doc | qwen3.5:latest | ✅ | 5.1 | 24007 |
| ollama | qwen3-coder:30b | ✅ | 13.9 | 46059 |
| ollama | qwen3.5:latest | ✅ | 6.7 | 22846 |
| timer | qwen3-coder:30b | ✅ | 49.6 | 76671 |
| timer | qwen3.5:latest | ✅ | 6.1 | 23093 |
