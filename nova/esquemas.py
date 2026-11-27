from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SinExtras(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Solicitud(SinExtras):
    cliente_id: str = Field(min_length=1, max_length=64)
    fecha_hora: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}$")
    mensajes: list[str] = Field(min_length=1, max_length=50)

    @field_validator("fecha_hora")
    @classmethod
    def fecha_real(cls, valor):
        datetime.fromisoformat(valor)
        return valor

    @field_validator("mensajes")
    @classmethod
    def mensajes_validos(cls, mensajes):
        if any(not mensaje.strip() or len(mensaje) > 4000 for mensaje in mensajes):
            raise ValueError("Cada mensaje debe contener entre 1 y 4000 caracteres")
        return mensajes


class Mencion(SinExtras):
    texto: str
    producto: str
    candidatos: list[str]
    cantidad: int | None = Field(ge=1, le=1000000)
    unidad: Literal["venta", "suelta", "docena"]
    operacion: Literal["sumar", "corregir", "quitar"]


class Interpretacion(SinExtras):
    pedido: bool
    habitual: bool
    menciones: list[Mencion]



MotivoPendiente = Literal[
    "producto_ambiguo", "producto_no_existe", "agotado_sin_sustituto", "cantidad_no_convertible"
]
MotivoRevision = Literal[
    "producto_ambiguo", "producto_no_existe", "agotado_sin_sustituto",
    "cantidad_no_convertible", "credito_excedido"
]


class Linea(SinExtras):
    sku: str
    cantidad: int = Field(gt=0)
    precio_unitario: float
    descuento_pct: float
    subtotal: float


class Sustitucion(SinExtras):
    sku_solicitado: str
    sku_entregado: str
    cantidad: int = Field(gt=0)


class Pendiente(SinExtras):
    motivo: MotivoPendiente
    texto: str
    opciones: list[str]


class Respuesta(SinExtras):
    cliente_id: str
    estado: Literal["confirmado", "requiere_revision", "fuera_de_alcance"]
    lineas: list[Linea]
    total: float
    fecha_entrega: str | None
    sustituciones: list[Sustitucion]
    pendientes: list[Pendiente]
    motivos_revision: list[MotivoRevision]
    mensaje_cliente: str
