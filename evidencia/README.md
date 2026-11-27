# Evidencia de la comparación

Se ejecutaron 12 pedidos docentes y 3 casos propios con cada alternativa. OpenRouter reportó costo cero en las 30 respuestas. La comparación cubre esta muestra inicial.

| Modelo | Pedidos exactos | Latencia mediana | Latencia p95 | Costo |
| --- | ---: | ---: | ---: | ---: |
| Particle 1 | 11/15 (73.3 %) | 6.77 s | 17.45 s | US$0 |
| Nemotron 3.5 Super VL | 9/15 (60.0 %) | 15.41 s | 34.27 s | US$0 |

[Resultados por campo y corridas](comparacion.json) · [Comparación en MLflow](comparacion-mlflow.png) · [Traza del caso propio P002](traza-mlflow.png)

Para reproducir la muestra, ejecuta `docker compose exec api python evaluar.py --limite 12`. En MLflow, el artefacto `casos.json` de cada corrida contiene los aciertos por campo y la fuente de cada costo.
