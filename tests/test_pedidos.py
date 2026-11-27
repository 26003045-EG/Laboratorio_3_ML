import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nova.api import crear_app
from nova.datos import cargar
from nova.esquemas import Interpretacion, Solicitud
from nova.negocio import calcular, fecha_entrega


RAIZ = Path(__file__).resolve().parents[1]
CASOS = [
    json.loads(linea)
    for linea in (RAIZ / "ejemplos/casos_propios.jsonl").read_text(encoding="utf8").splitlines()
]


def mencion(texto, producto, candidatos, cantidad=None, unidad="venta", operacion="sumar"):
    return dict(texto=texto, producto=producto, candidatos=candidatos,
                cantidad=cantidad, unidad=unidad, operacion=operacion)


def interpretar(menciones=(), pedido=True, habitual=False):
    return Interpretacion(pedido=pedido, habitual=habitual, menciones=list(menciones))


@pytest.fixture(scope="module")
def datos():
    return cargar(RAIZ / "datos")


def test_fecha_entrega_coincide_con_ejemplos(datos):
    ruta = RAIZ / "ejemplos/mensajes_dev.jsonl"
    for linea in ruta.read_text(encoding="utf8").splitlines():
        caso = json.loads(linea)
        esperado = caso["esperado"]["fecha_entrega"]
        entrada = caso["entrada"]
        if esperado:
            assert fecha_entrega(entrada["fecha_hora"], datos.clientes[entrada["cliente_id"]]) == esperado


@pytest.mark.parametrize("caso,extraccion", [
    (CASOS[0], interpretar([mencion("10 fardos de kola 600", "kola 600", ["B01"], 10)])),
    (CASOS[1], interpretar([
        mencion("Dos fardos de kola de 3 litros", "kola de 3 litros", ["B03"], 2),
        mencion("4 fardos de kola de 3 litros", "kola de 3 litros", ["B03"], 4, operacion="corregir"),
    ])),
    (CASOS[2], interpretar(pedido=False)),
])
def test_casos_propios(datos, caso, extraccion):
    resultado = calcular(datos, Solicitud(**caso["entrada"]), extraccion)
    assert {k: resultado[k] for k in caso["esperado"]} == caso["esperado"]


def test_unidades_pendientes_y_credito(datos):
    solicitud = Solicitud(cliente_id="C001", fecha_hora="2026-11-23T15:20", mensajes=[
        "100 fardos de kola 600, 48 latas de energía max, 36 botellas de kola 600, aceite, cerveza"
    ])
    extraccion = interpretar([
        mencion("100 fardos de kola 600", "kola 600", ["B01"], 100),
        mencion("48 latas de energía max", "energía max", ["B11"], 48, "suelta"),
        mencion("36 botellas de kola 600", "kola 600", ["B01"], 36, "suelta"),
        mencion("aceite", "aceite", ["A06", "A07"]),
        mencion("cerveza", "cerveza", ["NOEXISTE"]),
    ])
    resultado = calcular(datos, solicitud, extraccion)
    assert resultado["estado"] == "requiere_revision"
    assert {l["sku"]: l["cantidad"] for l in resultado["lineas"]} == {"B01": 100, "B11": 4}
    assert set(resultado["motivos_revision"]) == {
        "cantidad_no_convertible", "producto_ambiguo", "producto_no_existe", "credito_excedido"
    }


def test_corte_exacto(datos):
    cliente = datos.clientes["C001"]
    assert fecha_entrega("2026-11-25T13:59", cliente) == "2026-11-26"
    assert fecha_entrega("2026-11-25T14:00", cliente) == "2026-11-30"


class ModeloFalso:
    def extraer(self, mensajes):
        return interpretar(pedido=False), {}


def test_api_sin_mlflow(datos, monkeypatch):
    monkeypatch.delenv("MLFLOW_TRACKING_URI", raising=False)
    ruta = "/v1/pedidos/interpretar"
    entrada = CASOS[2]["entrada"]
    with TestClient(crear_app(datos, ModeloFalso())) as cliente:
        assert cliente.get("/health").json()["estado"] == "degradado"
        respuesta = cliente.post(ruta, json=entrada)
        assert respuesta.status_code == 200
        assert respuesta.json()["estado"] == "fuera_de_alcance"
        assert cliente.post(ruta, json={**entrada, "cliente_id": "FALSO"}).status_code == 404
        for cambios in ({"mensajes": []}, {"mensajes": [" "]}, {"fecha_hora": "2026-02-30T13:05"}):
            assert cliente.post(ruta, json={**entrada, **cambios}).status_code == 422



def test_historial_exclusion_y_agregado(datos):
    sku, cantidad = datos.habituales["C001"][0]
    nombre = datos.productos[sku]["nombre"]
    base = dict(datos.habituales["C001"])
    base.pop(sku)
    solicitud = Solicitud(
        cliente_id="C001", fecha_hora="2026-11-23T10:00",
        mensajes=[f"Lo de siempre, pero sin {nombre}. Agregue una de kola 600."],
    )
    extraccion = interpretar([
        mencion(nombre, nombre, [sku], operacion="quitar"),
        mencion("una de kola 600", "kola 600", ["B01"], 1),
    ], habitual=True)
    resultado = calcular(datos, solicitud, extraccion)
    cantidades = {linea["sku"]: linea["cantidad"] for linea in resultado["lineas"]}
    assert cantidades["B01"] == base.get("B01", 0) + 1
    if sku != "B01":
        assert sku not in cantidades


def test_round_half_up(datos):
    from dataclasses import replace

    original = datos.productos["B01"]
    producto = {**original, "precio": 1.005}
    nuevos_datos = replace(datos, productos={**datos.productos, "B01": producto})
    solicitud = Solicitud(
        cliente_id="C001", fecha_hora="2026-11-23T10:00", mensajes=["Mándeme kola 600."]
    )
    resultado = calcular(nuevos_datos, solicitud, interpretar([mencion("kola 600", "kola 600", ["B01"])]))
    assert resultado["total"] == 1.01