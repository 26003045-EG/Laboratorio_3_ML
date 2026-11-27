# Contexto del proyecto

NovaDistribuidora interpreta pedidos recibidos por WhatsApp. El contrato está en el anexo del laboratorio y las reglas en el archivo docente politicas.md, que se distribuye por separado.

- Conserva el contrato de FastAPI y usa el catálogo local como fuente de SKU, unidades y precios.
- El modelo extrae intenciones. Implementa las políticas comerciales con código determinista.
- Ejecuta `python -m pytest` tras modificar la API o las reglas.
- Mantén credenciales, datos docentes y trazas con mensajes reales fuera de Git.
