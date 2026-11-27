from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from nova.datos import normalizar


DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]


def fecha_entrega(fecha_hora, cliente):
    recepcion = datetime.fromisoformat(fecha_hora)
    fecha = recepcion.date() + timedelta(days=1 + (recepcion.hour >= 14))
    visitas = {normalizar(dia) for dia in cliente["dias_visita"].split(",")}
    for _ in DIAS:
        if DIAS[fecha.weekday()] in visitas:
            return fecha.isoformat()
        fecha += timedelta(days=1)
    raise ValueError("El cliente no tiene un día de visita válido")


def cantidad_venta(mencion, empaque):
    cantidad = mencion.cantidad or 1
    if mencion.unidad == "venta" or mencion.cantidad is None:
        return cantidad
    piezas = cantidad * (12 if mencion.unidad == "docena" else 1)
    cajas, resto = divmod(piezas, empaque)
    return cajas if not resto else None


def calcular(datos, solicitud, interpretacion):
    cliente = datos.clientes[solicitud.cliente_id]
    cantidades = defaultdict(int)
    pendientes = []
    sustituciones = []
    lineas = []

    def pendiente(motivo, texto, opciones=()):
        pendientes.append({"motivo": motivo, "texto": texto, "opciones": sorted(opciones)})

    if interpretacion.pedido and interpretacion.habitual:
        habitual = datos.habituales.get(solicitud.cliente_id, [])
        for sku, cantidad in habitual:
            cantidades[sku] += cantidad

    mensajes = [" " + normalizar(texto) + " " for texto in solicitud.mensajes]
    for mencion in interpretacion.menciones if interpretacion.pedido else []:
        fragmento = normalizar(mencion.texto)
        if not fragmento or not any(f" {fragmento} " in mensaje for mensaje in mensajes):
            continue
        nombre = normalizar(mencion.producto)
        candidatos = set(mencion.candidatos) & datos.productos.keys()
        if nombre and f" {nombre} " in f" {fragmento} ":
            candidatos = datos.alias.get(nombre, candidatos)
        if not candidatos:
            pendiente("producto_no_existe", mencion.texto)
            continue
        if len(candidatos) > 1:
            pendiente("producto_ambiguo", mencion.texto, candidatos)
            continue
        sku = next(iter(candidatos))
        if mencion.operacion in {"quitar", "corregir"}:
            cantidades.pop(sku, None)
            pendientes[:] = [
                item for item in pendientes
                if item["motivo"] != "cantidad_no_convertible" or item["opciones"] != [sku]
            ]
        if mencion.operacion == "quitar":
            continue
        cantidad = cantidad_venta(mencion, datos.productos[sku]["unidades_por_empaque"])
        if cantidad is None:
            pendiente("cantidad_no_convertible", mencion.texto, [sku])
        else:
            cantidades[sku] += cantidad

    entregados = defaultdict(int)
    for sku, cantidad in cantidades.items():
        producto = datos.productos[sku]
        if producto["disponible"]:
            entregados[sku] += cantidad
            continue
        sustituto = producto["sustituto_sku"]
        if sustituto in datos.productos and datos.productos[sustituto]["disponible"]:
            entregados[sustituto] += cantidad
            sustituciones.append({"sku_solicitado": sku, "sku_entregado": sustituto, "cantidad": cantidad})
        else:
            pendiente("agotado_sin_sustituto", producto["nombre"], [sku])

    total = Decimal(0)
    for sku, cantidad in entregados.items():
        producto = datos.productos[sku]
        precio = Decimal(str(producto["precio"]))
        descuento = max(
            (pct for minimo, pct in datos.descuentos.get(producto["categoria"], []) if cantidad >= minimo),
            default=0,
        )
        subtotal = (cantidad * precio * (1 - Decimal(str(descuento)) / 100)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        total += subtotal
        lineas.append({
            "sku": sku, "cantidad": cantidad, "precio_unitario": float(precio),
            "descuento_pct": descuento, "subtotal": float(subtotal),
        })

    if interpretacion.pedido and not lineas and not pendientes:
        pendiente("producto_no_existe", " / ".join(solicitud.mensajes))

    motivos = list(dict.fromkeys(item["motivo"] for item in pendientes))
    if lineas and Decimal(str(cliente["saldo_pendiente"])) + total > Decimal(str(cliente["limite_credito"])):
        motivos.append("credito_excedido")
    fecha = fecha_entrega(solicitud.fecha_hora, cliente) if interpretacion.pedido else None
    if motivos:
        estado = "requiere_revision"
        mensaje = "¡Gracias por escribirnos! Un asesor revisará y confirmará su pedido."
    elif lineas:
        estado = "confirmado"
        resumen = ", ".join(f"{cantidad} × {datos.productos[sku]['nombre']}" for sku, cantidad in entregados.items())
        aviso = " Se aplicaron sustituciones de productos agotados." if sustituciones else ""
        mensaje = f"¡Gracias! Su pedido de {resumen}, por Q{total:.2f}, se entregará el {fecha}.{aviso}"
    else:
        estado = "fuera_de_alcance"
        mensaje = "¡Gracias por escribirnos! ¿En qué podemos ayudarle?"
    return {
        "cliente_id": solicitud.cliente_id, "estado": estado, "lineas": lineas,
        "total": float(total), "fecha_entrega": fecha, "sustituciones": sustituciones,
        "pendientes": pendientes, "motivos_revision": motivos, "mensaje_cliente": mensaje,
    }

