from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import MovimientoStock, Producto


@transaction.atomic
def registrar_movimiento(
    *,
    producto: Producto,
    tipo: str,
    cantidad: int,
    motivo: str,
    nota: str = "",
    usuario=None,
) -> MovimientoStock:
    producto = Producto.objects.select_for_update().get(pk=producto.pk)
    stock_antes = producto.stock_actual

    if cantidad <= 0:
        raise ValidationError("La cantidad debe ser mayor a cero.")

    if tipo == MovimientoStock.Tipo.ENTRADA:
        stock_despues = stock_antes + cantidad
    elif tipo == MovimientoStock.Tipo.SALIDA:
        if cantidad > stock_antes:
            raise ValidationError("La salida no puede dejar el stock en negativo.")
        stock_despues = stock_antes - cantidad
    else:
        raise ValidationError("Tipo de movimiento no valido.")

    producto.stock_actual = stock_despues
    producto.save(update_fields=["stock_actual", "actualizado_en"])

    return MovimientoStock.objects.create(
        producto=producto,
        tipo=tipo,
        cantidad=cantidad,
        stock_antes=stock_antes,
        stock_despues=stock_despues,
        motivo=motivo,
        nota=nota,
        usuario=usuario if getattr(usuario, "is_authenticated", False) else None,
    )


@transaction.atomic
def ajustar_stock(
    *,
    producto: Producto,
    nuevo_stock: int,
    motivo: str,
    nota: str = "",
    usuario=None,
) -> MovimientoStock:
    producto = Producto.objects.select_for_update().get(pk=producto.pk)
    stock_antes = producto.stock_actual

    if nuevo_stock < 0:
        raise ValidationError("El stock no puede ser negativo.")

    producto.stock_actual = nuevo_stock
    producto.save(update_fields=["stock_actual", "actualizado_en"])

    return MovimientoStock.objects.create(
        producto=producto,
        tipo=MovimientoStock.Tipo.AJUSTE,
        cantidad=abs(nuevo_stock - stock_antes),
        stock_antes=stock_antes,
        stock_despues=nuevo_stock,
        motivo=motivo,
        nota=nota,
        usuario=usuario if getattr(usuario, "is_authenticated", False) else None,
    )
