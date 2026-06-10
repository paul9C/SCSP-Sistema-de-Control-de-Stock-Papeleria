from django.db.models import F

from .models import Producto


def productos_para_restock():
    return (
        Producto.objects.select_related("categoria")
        .filter(
            activo=True,
            categoria__activa=True,
            stock_minimo__gt=0,
            stock_actual__lte=F("stock_minimo"),
        )
        .order_by("categoria__orden", "categoria__nombre", "nombre")
    )
