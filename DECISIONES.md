# Decisiones

## Extracción estructurada

Una llamada de LangChain interpreta todos los mensajes en orden y extrae candidatos, cantidades e intenciones de agregar, corregir o quitar. Se eligió una sola llamada para conservar las correcciones entre mensajes. Un agente con búsquedas sucesivas podría reducir el catálogo enviado, pero incorporaría más pasos de red y el catálogo actual es pequeño.

La salida del modelo carece de campos de precio, descuento, crédito y fecha. El motor comprueba que los fragmentos correspondan al texto original, valida los candidatos con el catálogo y aplica las reglas desde los Parquet. Los alias exactos conocidos ayudan a conservar opciones ambiguas. La asociación de nombres libres sigue dependiendo del extractor.

## Reglas comerciales

Se usa Decimal con redondeo mitad hacia arriba y se acumulan cantidades por SKU entregado. La fecha toma la primera visita posterior a la fecha efectiva de recepción. La hora 14:00 mueve esa fecha efectiva al día siguiente. Las confirmaciones se forman a partir del resultado calculado y en revisión remiten a un asesor.

## Modelos

Se eligió Particle 1 después de comparar dos modelos gratuitos que admiten salida estructurada en OpenRouter. En los mismos 15 casos, acertó 11 pedidos completos, con mediana de 6.77 s, frente a 9 pedidos y 15.41 s de Nemotron 3.5 Super VL. Ambos reportaron US$0 en esta muestra. Particle 1 logró 14/15 aciertos en líneas y total, pero solo 11/15 en pendientes. Los desacuerdos en pendientes explican buena parte de los errores exactos y justifican ampliar la evaluación con más casos ambiguos y de pedidos habituales.

GPT-4.1 Mini y GPT-4.1 fueron las alternativas iniciales de pago. OpenRouter devolvió HTTP 402 por falta de saldo, por lo que el análisis usa Particle 1 y Nemotron. La comparación mantuvo fijos los casos, las reglas, el mensaje de sistema y la temperatura. La muestra corresponde a los primeros 12 casos docentes y a los tres casos propios. Las cuotas y la disponibilidad de los modelos gratuitos pueden variar.

Consulta los resultados completos y las capturas en [evidencia](evidencia/README.md).

## Trazas y evaluación

Las reglas se prueban con interpretaciones preparadas. La evaluación completa comprueba el extractor y el motor juntos, muestra aciertos por campo y registra errores para evitar que una caída parezca una mejora de calidad. La API comprueba MLflow con un tiempo de espera corto y puede interpretar pedidos durante una interrupción de ese servicio.
