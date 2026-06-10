from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("categorias/", views.CategoriaListView.as_view(), name="categoria_list"),
    path("categorias/nueva/", views.CategoriaCreateView.as_view(), name="categoria_create"),
    path(
        "categorias/<int:pk>/editar/",
        views.CategoriaUpdateView.as_view(),
        name="categoria_update",
    ),
    path("productos/", views.ProductoListView.as_view(), name="producto_list"),
    path("productos/nuevo/", views.ProductoCreateView.as_view(), name="producto_create"),
    path(
        "productos/<int:pk>/editar/",
        views.ProductoUpdateView.as_view(),
        name="producto_update",
    ),
    path(
        "productos/<int:pk>/entrada/",
        views.ProductoEntradaView.as_view(),
        name="producto_entrada",
    ),
    path(
        "productos/<int:pk>/venta/",
        views.ProductoVentaView.as_view(),
        name="producto_venta",
    ),
    path(
        "productos/venta-rapida/",
        views.VentaRapidaView.as_view(),
        name="venta_rapida",
    ),
    path(
        "productos/entrada-masa/",
        views.EntradaMasaView.as_view(),
        name="entrada_masa",
    ),
    path(
        "productos/<int:pk>/ajustar/",
        views.AjusteStockView.as_view(),
        name="producto_ajustar",
    ),
    path("movimientos/", views.MovimientoListView.as_view(), name="movimiento_list"),
    path("movimientos/nuevo/", views.EntradaMasaView.as_view(), name="movimiento_create"),
    path("restock/", views.restock, name="restock"),
    path("restock/pdf/", views.restock_pdf, name="restock_pdf"),
]
