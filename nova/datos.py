import os
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import pyarrow.parquet as parquet


def normalizar(texto):
    letras = unicodedata.normalize("NFKD", texto.casefold())
    sin_tildes = "".join(letra for letra in letras if not unicodedata.combining(letra))
    return " ".join(re.findall(r"[a-z0-9]+", sin_tildes))


@dataclass
class Datos:
    productos: dict
    clientes: dict
    alias: dict
    descuentos: dict
    habituales: dict

    def catalogo(self):
        alias_por_sku = defaultdict(list)
        for alias, skus in self.alias.items():
            for sku in skus:
                alias_por_sku[sku].append(alias)
        return [
            [sku, producto["nombre"], producto["unidad_venta"], alias_por_sku[sku]]
            for sku, producto in self.productos.items()
        ]


def cargar(carpeta=None):
    carpeta = Path(carpeta or os.getenv("DATOS_DIR", "datos"))

    def filas(nombre):
        return parquet.read_table(carpeta / f"{nombre}.parquet").to_pylist()

    productos = {fila["sku"]: fila for fila in filas("productos")}
    clientes = {fila["cliente_id"]: fila for fila in filas("clientes")}
    alias = defaultdict(set)
    for sku, producto in productos.items():
        alias[normalizar(producto["nombre"])].add(sku)
    for fila in filas("sinonimos"):
        alias[normalizar(fila["alias"])].add(fila["sku"])

    descuentos = defaultdict(list)
    for fila in filas("precios_escala"):
        descuentos[fila["categoria"]].append((fila["cantidad_minima"], fila["descuento_pct"]))

    por_pedido = defaultdict(list)
    ultimo = {}
    for fila in filas("historial_pedidos"):
        if fila["estado"] == "entregado":
            cliente = fila["cliente_id"]
            clave = (fila["fecha_entrega"], fila["pedido_id"])
            ultimo[cliente] = max(ultimo.get(cliente, clave), clave)
            por_pedido[cliente, clave].append((fila["sku"], fila["cantidad"]))
    habituales = {cliente: por_pedido[cliente, clave] for cliente, clave in ultimo.items()}
    return Datos(productos, clientes, alias, descuentos, habituales)

