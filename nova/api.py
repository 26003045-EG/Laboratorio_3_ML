from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, HTTPException

from nova.datos import cargar
from nova.esquemas import Respuesta, Solicitud
from nova.modelo import Extractor
from nova.negocio import calcular
from nova.observacion import disponible, traza


def crear_app(datos=None, extractor=None):
    @asynccontextmanager
    async def inicio(app):
        app.state.datos = datos if datos is not None else cargar()
        app.state.extractor = extractor if extractor is not None else Extractor(app.state.datos.catalogo())
        yield

    app = FastAPI(title="NovaDistribuidora", lifespan=inicio)

    @app.get("/health")
    def salud():
        if disponible():
            return {"estado": "ok"}
        return {"estado": "degradado", "motivo": "MLflow no disponible"}

    @app.post("/v1/pedidos/interpretar", response_model=Respuesta)
    def interpretar(solicitud: Solicitud):
        repositorio = app.state.datos
        if solicitud.cliente_id not in repositorio.clientes:
            raise HTTPException(404, "Cliente inexistente")
        with traza("interpretar_pedido", solicitud.model_dump(), disponible()) as span:
            inicio_modelo = perf_counter()
            try:
                interpretacion, uso = app.state.extractor.extraer(solicitud.mensajes)
            except Exception as error:
                if span:
                    span.set_attribute("error", type(error).__name__)
                raise HTTPException(502, "El proveedor no pudo interpretar los mensajes") from error
            latencia = perf_counter() - inicio_modelo
            respuesta = calcular(repositorio, solicitud, interpretacion)
            if span:
                span.set_outputs(respuesta)
                span.set_attributes({k: v for k, v in uso.items() if v is not None})
                span.set_attribute("latencia_modelo_s", latencia)
        return respuesta

    return app


app = crear_app()

