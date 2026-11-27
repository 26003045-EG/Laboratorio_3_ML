# NovaDistribuidora

La API convierte mensajes de WhatsApp en propuestas de pedido. LangChain extrae las menciones con un esquema estructurado. Python verifica el catálogo y aplica las políticas de cantidades, sustituciones, descuentos, crédito y fechas.

## Arranque

1. Coloca los cinco Parquet docentes en `datos/` y `mensajes_dev.jsonl` en `ejemplos/`.
2. Copia `.env.example` a `.env` y configura `OPENROUTER_API_KEY`. Los modelos se pueden ajustar en ese mismo archivo.
3. Ejecuta `docker compose up --build`. La documentación de la API abre en http://localhost:8000/docs y MLflow en http://localhost:5000.

El endpoint `POST /v1/pedidos/interpretar` recibe un cliente, la hora local del último mensaje y los mensajes en orden cronológico.

```json
{
  "cliente_id": "C001",
  "fecha_hora": "2026-11-23T15:20",
  "mensajes": ["Buenas, mándeme 2 fardos de kola 600", "y 48 latas de energía max"]
}
```

`GET /health` devuelve `degradado` durante una caída de MLflow. Para comprobarlo, ejecuta `docker compose stop mlflow`, consulta la salud y envía el mismo pedido. Puedes restaurarlo con `docker compose start mlflow`.

## Pruebas

Con Python 3.12, instala `python -m pip install -r requirements.txt` y ejecuta `python -m pytest` desde la raíz. Las pruebas usan los archivos docentes y un extractor inyectado que funciona sin credenciales.

## Evaluación

Con ambos servicios activos, ejecuta `docker compose exec api python evaluar.py --limite 12` para reproducir la muestra de la entrega. Usa `--limite 3` para una comprobación corta. Omite el límite para evaluar todos los casos si tu cuenta tiene cuota suficiente.

La comparación usa los mismos pedidos para ambos modelos y califica estado, líneas, total, fecha, sustituciones, pendientes y motivos. La métrica de pedido exacto exige acertar todos los campos. El costo se registra en USD a partir del valor de OpenRouter o de una estimación con los tokens y tarifas del catálogo. La salida identifica cuántos casos tienen costo y registra las dos medianas y percentiles 95 de latencia.

En MLflow, abre el experimento `nova-evaluacion` para comparar las corridas y ver las trazas. El evaluador exporta el resumen a `evidencia/comparacion.json`. Las solicitudes normales generan trazas en el experimento predeterminado. Usa únicamente mensajes de prueba al preparar capturas para la entrega.
