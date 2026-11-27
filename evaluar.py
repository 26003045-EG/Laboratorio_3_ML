import argparse
import hashlib
import json
import os
from pathlib import Path
from statistics import mean, median, quantiles
from time import perf_counter

import httpx
import mlflow

from nova.datos import cargar, normalizar
from nova.esquemas import Solicitud
from nova.modelo import Extractor
from nova.negocio import calcular
from nova.observacion import traza


def canonico(campo, valor):
    if campo == "pendientes":
        return sorted((v["motivo"], normalizar(v["texto"]), sorted(v["opciones"])) for v in valor)
    if campo in {"lineas", "sustituciones"}:
        return sorted(tuple(sorted(v.items())) for v in valor)
    if campo == "motivos_revision":
        return sorted(valor)
    return valor


def probar(caso, datos, extractor, tarifa):
    solicitud = Solicitud.model_validate(caso["entrada"])
    campos = caso["esperado"]
    with traza("evaluar_pedido", {"caso": caso["id"]}, True) as span:
        inicio = perf_counter()
        uso = {}
        error = None
        try:
            interpretacion, uso = extractor.extraer(solicitud.mensajes)
            respuesta = calcular(datos, solicitud, interpretacion)
            aciertos = {
                k: canonico(k, respuesta[k]) == canonico(k, v) for k, v in campos.items()
            }
        except Exception as exc:
            aciertos = dict.fromkeys(campos, False)
            error = type(exc).__name__
        segundos = perf_counter() - inicio
        costo = uso.get("costo_usd")
        fuente = "proveedor" if costo is not None else None
        if costo is None and tarifa and all(uso.get(k) is not None for k in ("tokens_entrada", "tokens_salida")):
            costo = (
                uso["tokens_entrada"] * float(tarifa["prompt"])
                + uso["tokens_salida"] * float(tarifa["completion"])
                + float(tarifa.get("request", 0))
            )
            fuente = "estimado_tarifa_catalogo"
        fila = {
            "id": caso["id"], "tipo": caso["tipo"], "segundos": segundos,
            **uso, "costo_usd": costo, "fuente_costo": fuente, "error": error,
            "exacto": all(aciertos.values()), "campos": aciertos,
        }
        if span:
            span.set_outputs(fila)
        return fila


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limite", type=int, help="Limita únicamente los ejemplos de desarrollo")
    args = parser.parse_args()
    if "MLFLOW_TRACKING_URI" not in os.environ:
        parser.error("Configura MLFLOW_TRACKING_URI")
    if not os.getenv("OPENROUTER_API_KEY"):
        parser.error("Configura OPENROUTER_API_KEY")
    archivos = [Path("ejemplos/mensajes_dev.jsonl"), Path("ejemplos/casos_propios.jsonl")]
    huellas = {archivo.name: hashlib.sha256(archivo.read_bytes()).hexdigest() for archivo in archivos}
    desarrollo, propios = [
        [json.loads(linea) for linea in archivo.read_text(encoding="utf-8").splitlines() if linea.strip()]
        for archivo in archivos
    ]
    casos = desarrollo[:args.limite] + propios
    datos = cargar()
    modelos = [
        os.getenv("OPENROUTER_MODEL", "particle-ai/particle-1:free"),
        os.getenv("OPENROUTER_MODEL_ALTERNATIVO", "nvidia/nemotron-3.5-super-vl:free"),
    ]
    if modelos[0] == modelos[1]:
        parser.error("Configura dos modelos distintos")

    tarifas = {}
    try:
        respuesta = httpx.get("https://openrouter.ai/api/v1/models", timeout=10)
        respuesta.raise_for_status()
        tarifas = {item["id"]: item["pricing"] for item in respuesta.json()["data"]}
    except httpx.HTTPError:
        print("No se pudo consultar el catálogo de tarifas. Se usará el costo reportado por el proveedor.")

    mlflow.set_experiment("nova-evaluacion")
    comparacion = []
    for modelo in modelos:
        extractor = Extractor(datos.catalogo(), modelo)
        with mlflow.start_run(run_name=modelo) as run:
            mlflow.log_params({"modelo": modelo, "casos": len(casos), **huellas})
            filas = [probar(caso, datos, extractor, tarifas.get(modelo)) for caso in casos]
            costos = [fila["costo_usd"] for fila in filas if fila["costo_usd"] is not None]
            latencias = [fila["segundos"] for fila in filas]
            metricas = {
                "pedido_exacto": mean(fila["exacto"] for fila in filas),
                "errores": sum(fila["error"] is not None for fila in filas),
                "latencia_mediana_s": median(latencias),
                "latencia_p95_s": quantiles(latencias, n=20, method="inclusive")[18] if len(latencias) > 1 else latencias[0],
                "casos_con_costo": len(costos),
            }
            if costos:
                metricas["costo_promedio_usd"] = mean(costos)
                metricas["costo_observado_usd"] = sum(costos)
            for campo in filas[0]["campos"]:
                metricas[f"exactitud_{campo}"] = mean(fila["campos"][campo] for fila in filas)
            mlflow.log_metrics(metricas)
            mlflow.log_dict(filas, "casos.json")
            comparacion.append({"modelo": modelo, "run_id": run.info.run_id, **metricas})

    carpeta = Path("evidencia")
    carpeta.mkdir(exist_ok=True)
    archivo = carpeta / "comparacion.json"
    archivo.write_text(json.dumps({"datos_sha256": huellas, "resultados": comparacion}, indent=2), encoding="utf-8")
    print(archivo.read_text(encoding="utf-8"))
    if any(resultado["errores"] == len(casos) for resultado in comparacion):
        raise SystemExit("Al menos un modelo falló en todos los casos")


if __name__ == "__main__":
    main()

