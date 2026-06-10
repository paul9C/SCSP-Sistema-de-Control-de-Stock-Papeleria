from django.contrib import admin

from .models import Categoria, MovimientoStock, Producto


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "orden", "activa", "actualizado_en")
    list_filter = ("activa",)
    search_fields = ("nombre",)
    ordering = ("orden", "nombre")


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "categoria",
        "stock_actual",
        "stock_minimo",
        "precio",
        "activo",
    )
    list_filter = ("activo", "categoria")
    search_fields = ("nombre", "categoria__nombre")
    autocomplete_fields = ("categoria",)
    ordering = ("categoria__orden", "categoria__nombre", "nombre")


@admin.register(MovimientoStock)
class MovimientoStockAdmin(admin.ModelAdmin):
    list_display = (
        "creado_en",
        "producto",
        "tipo",
        "cantidad",
        "stock_antes",
        "stock_despues",
        "usuario",
    )
    list_filter = ("tipo", "creado_en")
    search_fields = ("producto__nombre", "producto__categoria__nombre", "motivo", "nota")
    autocomplete_fields = ("producto", "usuario")
    readonly_fields = ("creado_en",)
    ordering = ("-creado_en", "-id")
