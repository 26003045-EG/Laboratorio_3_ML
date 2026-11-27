import logging
import os
from contextlib import ExitStack, contextmanager

import httpx


def disponible():
    uri = os.getenv("MLFLOW_TRACKING_URI", "")
    if not uri:
        return False
    try:
        return httpx.get(uri.rstrip("/") + "/health", timeout=0.5, trust_env=False).is_success
    except httpx.HTTPError:
        return False


@contextmanager
def traza(nombre, entrada, habilitada):
    with ExitStack() as stack:
        span = None
        if habilitada:
            try:
                os.environ.setdefault("MLFLOW_HTTP_REQUEST_TIMEOUT", "2")
                os.environ.setdefault("MLFLOW_HTTP_REQUEST_MAX_RETRIES", "0")
                import mlflow

                span = stack.enter_context(mlflow.start_span(name=nombre))
                span.set_inputs(entrada)
            except Exception:
                logging.getLogger(__name__).warning("No se pudo iniciar la traza", exc_info=True)
        try:
            yield span
        finally:
            try:
                stack.close()
            except Exception:
                logging.getLogger(__name__).warning("No se pudo guardar la traza", exc_info=True)

