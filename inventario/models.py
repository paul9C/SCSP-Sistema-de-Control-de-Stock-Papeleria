from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Categoria(models.Model):
    nombre = models.CharField(max_length=120, unique=True)
    orden = models.PositiveIntegerField(default=0, db_index=True)
    activa = models.BooleanField(default=True, db_index=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["orden", "nombre"]
        verbose_name = "categoria"
        verbose_name_plural = "categorias"

    def __str__(self):
        return self.nombre


class Producto(models.Model):
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="productos",
    )
    nombre = models.CharField(max_length=180)
    precio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        help_text="Precio informativo. No se usa para caja ni ingresos.",
    )
    stock_actual = models.PositiveIntegerField(default=0, db_index=True)
    stock_minimo = models.PositiveIntegerField(default=0, db_index=True)
    activo = models.BooleanField(default=True, db_index=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["categoria__orden", "categoria__nombre", "nombre"]
        constraints = [
            models.UniqueConstraint(
                fields=["categoria", "nombre"],
                name="producto_unico_por_categoria",
            )
        ]
        indexes = [
            models.Index(fields=["categoria", "nombre"]),
            models.Index(fields=["activo", "stock_actual", "stock_minimo"]),
        ]
        verbose_name = "producto"
        verbose_name_plural = "productos"

    def __str__(self):
        return self.nombre

    @property
    def bajo_minimo(self):
        return self.activo and self.stock_minimo > 0 and self.stock_actual <= self.stock_minimo

    @property
    def cantidad_sugerida(self):
        if not self.bajo_minimo:
            return 0
        return max(self.stock_minimo - self.stock_actual, 0)


class MovimientoStock(models.Model):
    class Tipo(models.TextChoices):
        ENTRADA = "entrada", "Entrada"
        SALIDA = "salida", "Salida"
        AJUSTE = "ajuste", "Ajuste"

    producto = models.ForeignKey(
        Producto,
        on_delete=models.PROTECT,
        related_name="movimientos",
    )
    tipo = models.CharField(max_length=10, choices=Tipo.choices, db_index=True)
    cantidad = models.PositiveIntegerField(default=0)
    stock_antes = models.PositiveIntegerField()
    stock_despues = models.PositiveIntegerField()
    motivo = models.CharField(max_length=160)
    nota = models.TextField(blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movimientos_stock",
    )
    creado_en = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-creado_en", "-id"]
        indexes = [
            models.Index(fields=["producto", "-creado_en"]),
            models.Index(fields=["tipo", "-creado_en"]),
        ]
        verbose_name = "movimiento de stock"
        verbose_name_plural = "movimientos de stock"

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.producto} ({self.cantidad})"
