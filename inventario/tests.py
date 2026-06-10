from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .management.commands.importar_catalogo import parse_catalogo
from .models import Categoria, MovimientoStock, Producto
from .selectors import productos_para_restock
from .services import ajustar_stock, registrar_movimiento


class ImportarCatalogoTests(TestCase):
    def test_parser_lee_categorias_productos_y_subtitulos(self):
        path = Path(__file__).resolve().parent.parent / "categorias-productos.md"
        items = list(parse_catalogo(path))
        categorias = [item for item in items if item[0] == "categoria"]
        productos = [item for item in items if item[0] == "producto"]

        self.assertEqual(len(categorias), 15)
        self.assertEqual(len(productos), 318)
        nombres = {item[1]["nombre"] for item in productos}
        self.assertIn("Cómic brillante - Rosado", nombres)
        self.assertIn("Cómic normal - Multicolor tipo arcoíris", nombres)

    def test_comando_importa_catalogo_sin_duplicar(self):
        path = Path(__file__).resolve().parent.parent / "categorias-productos.md"
        out = StringIO()

        call_command("importar_catalogo", str(path), stdout=out)
        self.assertEqual(Categoria.objects.count(), 15)
        self.assertEqual(Producto.objects.count(), 318)

        call_command("importar_catalogo", str(path), stdout=out)
        self.assertEqual(Categoria.objects.count(), 15)
        self.assertEqual(Producto.objects.count(), 318)


class MovimientoStockTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("cajero", password="test")
        self.categoria = Categoria.objects.create(nombre="Papeleria", orden=1)
        self.producto = Producto.objects.create(
            categoria=self.categoria,
            nombre="Resma A4",
            precio="3.50",
            stock_actual=10,
            stock_minimo=5,
        )

    def test_entrada_y_salida_actualizan_stock_y_dejan_historial(self):
        entrada = registrar_movimiento(
            producto=self.producto,
            tipo=MovimientoStock.Tipo.ENTRADA,
            cantidad=3,
            motivo="Compra proveedor",
            usuario=self.user,
        )
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 13)
        self.assertEqual(entrada.stock_antes, 10)
        self.assertEqual(entrada.stock_despues, 13)

        salida = registrar_movimiento(
            producto=self.producto,
            tipo=MovimientoStock.Tipo.SALIDA,
            cantidad=4,
            motivo="Salida mostrador",
            usuario=self.user,
        )
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 9)
        self.assertEqual(salida.stock_antes, 13)
        self.assertEqual(salida.stock_despues, 9)
        self.assertEqual(self.producto.precio, salida.producto.precio)

    def test_salida_no_puede_dejar_stock_negativo(self):
        with self.assertRaises(ValidationError):
            registrar_movimiento(
                producto=self.producto,
                tipo=MovimientoStock.Tipo.SALIDA,
                cantidad=99,
                motivo="Error",
            )
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 10)

    def test_ajuste_corrige_stock_y_deja_historial(self):
        movimiento = ajustar_stock(
            producto=self.producto,
            nuevo_stock=2,
            motivo="Conteo fisico",
            usuario=self.user,
        )
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock_actual, 2)
        self.assertEqual(movimiento.tipo, MovimientoStock.Tipo.AJUSTE)
        self.assertEqual(movimiento.stock_antes, 10)
        self.assertEqual(movimiento.stock_despues, 2)
        self.assertEqual(movimiento.cantidad, 8)


class RestockTests(TestCase):
    def setUp(self):
        self.categoria = Categoria.objects.create(nombre="Oficina", orden=1)

    def test_restock_solo_muestra_productos_activos_en_o_bajo_minimo(self):
        aparece = Producto.objects.create(
            categoria=self.categoria,
            nombre="Clips",
            stock_actual=5,
            stock_minimo=5,
        )
        Producto.objects.create(
            categoria=self.categoria,
            nombre="Grapas",
            stock_actual=0,
            stock_minimo=0,
        )
        Producto.objects.create(
            categoria=self.categoria,
            nombre="Tachuelas",
            stock_actual=20,
            stock_minimo=5,
        )
        Producto.objects.create(
            categoria=self.categoria,
            nombre="Archivador viejo",
            stock_actual=0,
            stock_minimo=2,
            activo=False,
        )

        self.assertEqual(list(productos_para_restock()), [aparece])


class PantallasTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("admin", password="test")
        self.categoria = Categoria.objects.create(nombre="Papeleria", orden=1)
        self.producto = Producto.objects.create(
            categoria=self.categoria,
            nombre="Papel bond",
            stock_actual=0,
            stock_minimo=2,
        )
        self.client.force_login(self.user)

    def test_pantallas_principales_responden(self):
        urls = [
            reverse("dashboard"),
            reverse("producto_list"),
            reverse("categoria_list"),
            reverse("movimiento_list"),
            reverse("movimiento_create") + f"?producto={self.producto.pk}&tipo={MovimientoStock.Tipo.ENTRADA}",
            reverse("restock"),
            reverse("venta_rapida"),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

    def test_ruta_entrada_y_venta_producto_responden(self):
        urls = [
            reverse("producto_entrada", args=[self.producto.pk]),
            reverse("producto_venta", args=[self.producto.pk]),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

    def test_venta_rapida_registra_varios_productos(self):
        categoria = Categoria.objects.create(nombre="Oficina", orden=2)
        producto1 = Producto.objects.create(
            categoria=categoria,
            nombre="Lapicera",
            stock_actual=8,
            stock_minimo=2,
        )
        producto2 = Producto.objects.create(
            categoria=categoria,
            nombre="Cuaderno",
            stock_actual=10,
            stock_minimo=3,
        )
        data = {
            "nota": "Cliente compró varias cosas",
            "producto": [str(producto1.pk), str(producto2.pk)],
            "cantidad": ["3", "5"],
        }
        response = self.client.post(reverse("venta_rapida"), data)
        self.assertEqual(response.status_code, 302)
        producto1.refresh_from_db()
        producto2.refresh_from_db()
        self.assertEqual(producto1.stock_actual, 5)
        self.assertEqual(producto2.stock_actual, 5)
        movimientos = MovimientoStock.objects.filter(tipo=MovimientoStock.Tipo.SALIDA)
        self.assertEqual(movimientos.count(), 2)

    def test_pdf_restock_responde_como_pdf(self):
        response = self.client.get(reverse("restock_pdf"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
