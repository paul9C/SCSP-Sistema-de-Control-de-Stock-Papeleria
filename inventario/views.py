from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, F, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, FormView, ListView, UpdateView
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .forms import (
    AjusteStockForm,
    CategoriaForm,
    MovimientoForm,
    ProductoForm,
    VentaMasivaForm,
)
from .models import Categoria, MovimientoStock, Producto
from .selectors import productos_para_restock
from .services import ajustar_stock, registrar_movimiento


class LoginRequiredMixinBase(LoginRequiredMixin):
    login_url = "login"


@login_required
def dashboard(request):
    restock_qs = productos_para_restock()
    resumen = {
        "productos": Producto.objects.filter(activo=True).count(),
        "categorias": Categoria.objects.filter(activa=True).count(),
        "unidades": Producto.objects.filter(activo=True).aggregate(total=Sum("stock_actual"))[
            "total"
        ]
        or 0,
        "restock": restock_qs.count(),
    }
    movimientos = MovimientoStock.objects.select_related(
        "producto", "producto__categoria", "usuario"
    )[:8]
    bajos = restock_qs[:8]
    return render(
        request,
        "inventario/dashboard.html",
        {"resumen": resumen, "movimientos": movimientos, "bajos": bajos},
    )


class CategoriaListView(LoginRequiredMixinBase, ListView):
    model = Categoria
    template_name = "inventario/categoria_list.html"
    context_object_name = "categorias"
    paginate_by = 30

    def get_queryset(self):
        qs = Categoria.objects.annotate(productos_total=Count("productos"))
        q = self.request.GET.get("q", "").strip()
        estado = self.request.GET.get("estado", "activas")
        if q:
            qs = qs.filter(nombre__icontains=q)
        if estado == "activas":
            qs = qs.filter(activa=True)
        elif estado == "inactivas":
            qs = qs.filter(activa=False)
        return qs.order_by("orden", "nombre")


class CategoriaCreateView(LoginRequiredMixinBase, CreateView):
    model = Categoria
    form_class = CategoriaForm
    template_name = "inventario/categoria_form.html"
    success_url = reverse_lazy("categoria_list")

    def form_valid(self, form):
        messages.success(self.request, "Categoria creada.")
        return super().form_valid(form)


class CategoriaUpdateView(LoginRequiredMixinBase, UpdateView):
    model = Categoria
    form_class = CategoriaForm
    template_name = "inventario/categoria_form.html"
    success_url = reverse_lazy("categoria_list")

    def form_valid(self, form):
        messages.success(self.request, "Categoria actualizada.")
        return super().form_valid(form)


class ProductoListView(LoginRequiredMixinBase, ListView):
    model = Producto
    template_name = "inventario/producto_list.html"
    context_object_name = "productos"
    paginate_by = 30

    def get_queryset(self):
        qs = Producto.objects.select_related("categoria")
        q = self.request.GET.get("q", "").strip()
        categoria = self.request.GET.get("categoria", "").strip()
        estado = self.request.GET.get("estado", "activos")

        if q:
            qs = qs.filter(
                Q(nombre__icontains=q) | Q(categoria__nombre__icontains=q)
            )
        if categoria:
            qs = qs.filter(categoria_id=categoria)
        if estado == "activos":
            qs = qs.filter(activo=True, categoria__activa=True)
        elif estado == "inactivos":
            qs = qs.filter(Q(activo=False) | Q(categoria__activa=False))
        elif estado == "bajo":
            qs = qs.filter(
                activo=True,
                categoria__activa=True,
                stock_minimo__gt=0,
                stock_actual__lte=F("stock_minimo"),
            )
        elif estado == "sin_stock":
            qs = qs.filter(activo=True, categoria__activa=True, stock_actual=0)

        return qs.order_by("categoria__orden", "categoria__nombre", "nombre")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categorias"] = Categoria.objects.filter(activa=True).order_by(
            "orden", "nombre"
        )
        return context


class ProductoCreateView(LoginRequiredMixinBase, CreateView):
    model = Producto
    form_class = ProductoForm
    template_name = "inventario/producto_form.html"
    success_url = reverse_lazy("producto_list")

    def form_valid(self, form):
        messages.success(self.request, "Producto creado.")
        return super().form_valid(form)


class ProductoUpdateView(LoginRequiredMixinBase, UpdateView):
    model = Producto
    form_class = ProductoForm
    template_name = "inventario/producto_form.html"
    success_url = reverse_lazy("producto_list")

    def form_valid(self, form):
        messages.success(self.request, "Producto actualizado.")
        return super().form_valid(form)


class MovimientoListView(LoginRequiredMixinBase, ListView):
    model = MovimientoStock
    template_name = "inventario/movimiento_list.html"
    context_object_name = "movimientos"
    paginate_by = 40

    def get_queryset(self):
        qs = MovimientoStock.objects.select_related(
            "producto", "producto__categoria", "usuario"
        )
        q = self.request.GET.get("q", "").strip()
        tipo = self.request.GET.get("tipo", "").strip()
        if q:
            qs = qs.filter(
                Q(producto__nombre__icontains=q)
                | Q(producto__categoria__nombre__icontains=q)
                | Q(motivo__icontains=q)
            )
        if tipo:
            qs = qs.filter(tipo=tipo)
        return qs


class MovimientoCreateView(LoginRequiredMixinBase, FormView):
    template_name = "inventario/movimiento_form.html"
    form_class = MovimientoForm
    success_url = reverse_lazy("movimiento_list")

    def dispatch(self, request, *args, **kwargs):
        self.producto = None
        self.tipo = request.GET.get("tipo")
        producto_pk = request.GET.get("producto")
        if producto_pk:
            self.producto = get_object_or_404(
                Producto.objects.select_related("categoria"),
                pk=producto_pk,
            )
        if self.tipo not in {MovimientoStock.Tipo.ENTRADA, MovimientoStock.Tipo.SALIDA}:
            return redirect("producto_list")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["titulo"] = (
            "Registrar entrada" if self.tipo == MovimientoStock.Tipo.ENTRADA else "Registrar venta"
        )
        context["producto"] = self.producto
        return context

    def get_initial(self):
        initial = super().get_initial()
        if self.producto:
            initial["producto"] = self.producto
        if self.tipo:
            initial["tipo"] = self.tipo
        if self.tipo == MovimientoStock.Tipo.SALIDA:
            initial["motivo"] = "Venta mostrador"
        return initial

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["producto"] = self.producto
        kwargs["tipo"] = self.tipo
        return kwargs

    def form_valid(self, form):
        try:
            registrar_movimiento(
                producto=form.cleaned_data["producto"],
                tipo=form.cleaned_data["tipo"],
                cantidad=form.cleaned_data["cantidad"],
                motivo=form.cleaned_data["motivo"],
                nota=form.cleaned_data["nota"],
                usuario=self.request.user,
            )
        except ValidationError as exc:
            form.add_error(None, exc.message if hasattr(exc, "message") else exc)
            return self.form_invalid(form)

        messages.success(self.request, "Movimiento registrado.")
        return super().form_valid(form)


class VentaRapidaView(LoginRequiredMixinBase, View):
    template_name = "inventario/venta_rapida.html"
    success_url = reverse_lazy("movimiento_list")

    def get(self, request, *args, **kwargs):
        productos = list(
            Producto.objects.filter(
                activo=True,
                categoria__activa=True,
            )
            .select_related("categoria")
            .order_by("categoria__orden", "categoria__nombre", "nombre")
            .values("pk", "nombre", "categoria__nombre", "stock_actual", "precio")
        )
        return render(
            request,
            self.template_name,
            {
                "form": VentaMasivaForm(),
                "productos": productos,
                "cart_items": [],
                "titulo": "Venta rápida",
            },
        )

    def post(self, request, *args, **kwargs):
        form = VentaMasivaForm(request.POST)
        product_ids = request.POST.getlist("producto")
        quantities = request.POST.getlist("cantidad")
        cart_items = []
        errors = []
        productos_qs = Producto.objects.filter(
            activo=True,
            categoria__activa=True,
        ).select_related("categoria")

        for index, (product_id, cantidad) in enumerate(zip(product_ids, quantities), start=1):
            if not product_id and not cantidad:
                continue
            if not product_id:
                errors.append(f"Fila {index}: seleccione un producto.")
                continue
            if not cantidad:
                errors.append(f"Fila {index}: ingrese la cantidad.")
                continue
            try:
                cantidad = int(cantidad)
            except ValueError:
                errors.append(f"Fila {index}: la cantidad debe ser un número.")
                continue
            if cantidad <= 0:
                errors.append(f"Fila {index}: la cantidad debe ser mayor a cero.")
                continue
            producto = productos_qs.filter(pk=product_id).first()
            if producto is None:
                errors.append(f"Fila {index}: producto inválido o inactivo.")
                continue
            if cantidad > producto.stock_actual:
                errors.append(
                    f"Fila {index}: no hay suficiente stock para {producto.nombre}."
                )
                continue
            cart_items.append({
                "producto": producto,
                "cantidad": cantidad,
                "categoria": producto.categoria.nombre,
            })

        if not cart_items:
            errors.append("Agregue al menos un producto para la venta.")

        if not form.is_valid():
            errors.append("Revisa la nota de la venta.")

        if errors:
            for error in errors:
                messages.error(request, error)
            productos = list(
                productos_qs.order_by("categoria__orden", "categoria__nombre", "nombre")
                .values("pk", "nombre", "categoria__nombre", "stock_actual", "precio")
            )
            return render(
                request,
                self.template_name,
                {
                    "form": form,
                    "productos": productos,
                    "cart_items": [
                        {
                            "id": item["producto"].pk,
                            "nombre": item["producto"].nombre,
                            "categoria": item["producto"].categoria.nombre,
                            "cantidad": item["cantidad"],
                            "stock_actual": item["producto"].stock_actual,
                        }
                        for item in cart_items
                    ],
                    "titulo": "Venta rápida",
                },
            )

        for item in cart_items:
            registrar_movimiento(
                producto=item["producto"],
                tipo=MovimientoStock.Tipo.SALIDA,
                cantidad=item["cantidad"],
                motivo="Venta mostrador",
                nota=form.cleaned_data["nota"],
                usuario=self.request.user,
            )

        messages.success(request, "Venta rápida registrada.")
        return redirect(self.success_url)


class EntradaMasaView(LoginRequiredMixinBase, View):
    template_name = "inventario/entrada_masa.html"
    success_url = reverse_lazy("movimiento_list")

    def get(self, request, *args, **kwargs):
        categorias = list(
            Categoria.objects.filter(activa=True)
            .values("pk", "nombre", "orden")
            .order_by("orden", "nombre")
        )
        productos = list(
            Producto.objects.filter(
                activo=True,
                categoria__activa=True,
            )
            .select_related("categoria")
            .order_by("categoria__orden", "categoria__nombre", "nombre")
            .values("pk", "nombre", "categoria__nombre", "precio", "stock_actual", "stock_minimo")
        )
        return render(
            request,
            self.template_name,
            {
                "form": VentaMasivaForm(),
                "productos": productos,
                "categorias": categorias,
                "cart_items": [],
                "titulo": "Entrada de productos",
            },
        )

    def post(self, request, *args, **kwargs):
        form = VentaMasivaForm(request.POST)
        product_ids = request.POST.getlist("producto")
        quantities = request.POST.getlist("cantidad")
        new_products = request.POST.getlist("nuevo_producto_nombre")
        new_categories = request.POST.getlist("nuevo_producto_categoria")
        new_prices = request.POST.getlist("nuevo_producto_precio")
        new_stock_minimos = request.POST.getlist("nuevo_producto_stock_minimo")
        new_cantidades = request.POST.getlist("nuevo_producto_cantidad")

        cart_items = []
        errors = []
        productos_qs = Producto.objects.filter(
            activo=True,
            categoria__activa=True,
        ).select_related("categoria")

        # Procesar productos existentes
        for index, (product_id, cantidad) in enumerate(zip(product_ids, quantities), start=1):
            if not product_id and not cantidad:
                continue
            if not product_id:
                errors.append(f"Fila {index}: seleccione un producto.")
                continue
            if not cantidad:
                errors.append(f"Fila {index}: ingrese la cantidad.")
                continue
            try:
                cantidad = int(cantidad)
            except ValueError:
                errors.append(f"Fila {index}: la cantidad debe ser un número.")
                continue
            if cantidad <= 0:
                errors.append(f"Fila {index}: la cantidad debe ser mayor a cero.")
                continue
            producto = productos_qs.filter(pk=product_id).first()
            if producto is None:
                errors.append(f"Fila {index}: producto inválido o inactivo.")
                continue
            cart_items.append({
                "producto": producto,
                "cantidad": cantidad,
                "es_nuevo": False,
            })

        # Procesar productos nuevos
        for index, (nombre, categoria_id, precio, stock_minimo, cantidad_nueva) in enumerate(
            zip(new_products, new_categories, new_prices, new_stock_minimos, new_cantidades), start=1
        ):
            if not nombre:
                continue
            if not categoria_id:
                errors.append(f"Nuevo producto {index}: seleccione una categoría.")
                continue
            try:
                categoria = Categoria.objects.get(pk=categoria_id, activa=True)
            except Categoria.DoesNotExist:
                errors.append(f"Nuevo producto {index}: categoría inválida.")
                continue
            try:
                precio = float(precio) if precio else 0
            except ValueError:
                errors.append(f"Nuevo producto {index}: el precio debe ser un número.")
                continue
            try:
                stock_minimo = int(stock_minimo) if stock_minimo else 0
            except ValueError:
                errors.append(f"Nuevo producto {index}: el stock mínimo debe ser un número.")
                continue

            # validar cantidad para la entrada
            try:
                cantidad_nueva = int(cantidad_nueva) if cantidad_nueva else 0
            except ValueError:
                errors.append(f"Nuevo producto {index}: la cantidad debe ser un número.")
                continue
            if cantidad_nueva <= 0:
                errors.append(f"Nuevo producto {index}: la cantidad debe ser mayor a cero.")
                continue

            # Crear o actualizar el producto
            producto, created = Producto.objects.get_or_create(
                categoria=categoria,
                nombre=nombre,
                defaults={
                    "precio": precio,
                    "stock_minimo": stock_minimo,
                    "stock_actual": 0,
                },
            )
            if created:
                cart_items.append({
                    "producto": producto,
                    "cantidad": cantidad_nueva,
                    "es_nuevo": True,
                    "categoria": categoria.nombre,
                    "nombre": nombre,
                    "precio": precio,
                    "stock_minimo": stock_minimo,
                })
            else:
                errors.append(f"El producto '{nombre}' ya existe en la categoría '{categoria.nombre}'.")

        if not cart_items:
            errors.append("Agregue al menos un producto para la entrada.")

        if not form.is_valid():
            errors.append("Revisa la nota de la entrada.")

        if errors:
            for error in errors:
                messages.error(request, error)
            categorias = list(
                Categoria.objects.filter(activa=True)
                .values("pk", "nombre", "orden")
                .order_by("orden", "nombre")
            )
            productos = list(
                productos_qs.order_by("categoria__orden", "categoria__nombre", "nombre")
                .values("pk", "nombre", "categoria__nombre", "precio", "stock_actual", "stock_minimo")
            )
            return render(
                request,
                self.template_name,
                {
                    "form": form,
                    "productos": productos,
                    "categorias": categorias,
                    "cart_items": [
                        {
                            "id": item["producto"].pk,
                            "nombre": item["producto"].nombre,
                            "categoria": item["producto"].categoria.nombre,
                            "cantidad": item["cantidad"],
                            "stock_actual": item["producto"].stock_actual,
                            "precio": str(item["producto"].precio),
                            "stock_minimo": item["producto"].stock_minimo,
                            "es_nuevo": item.get("es_nuevo", False),
                        }
                        for item in cart_items
                    ],
                    "titulo": "Entrada de productos",
                },
            )

        for item in cart_items:
            registrar_movimiento(
                producto=item["producto"],
                tipo=MovimientoStock.Tipo.ENTRADA,
                cantidad=item["cantidad"],
                motivo="Compra/Entrada",
                nota=form.cleaned_data["nota"],
                usuario=self.request.user,
            )

        messages.success(request, "Entrada de productos registrada.")
        return redirect(self.success_url)


class ProductoMovimientoView(LoginRequiredMixinBase, FormView):
    template_name = "inventario/movimiento_form.html"
    form_class = MovimientoForm
    success_url = reverse_lazy("movimiento_list")
    tipo = None
    titulo = ""
    motivo_inicial = ""

    def dispatch(self, request, *args, **kwargs):
        self.producto = get_object_or_404(
            Producto.objects.select_related("categoria"),
            pk=kwargs["pk"],
        )
        if self.tipo not in {MovimientoStock.Tipo.ENTRADA, MovimientoStock.Tipo.SALIDA}:
            return redirect("producto_list")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["titulo"] = self.titulo
        context["producto"] = self.producto
        return context

    def get_initial(self):
        initial = super().get_initial()
        initial["producto"] = self.producto
        initial["tipo"] = self.tipo
        if self.motivo_inicial:
            initial["motivo"] = self.motivo_inicial
        return initial

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["producto"] = self.producto
        kwargs["tipo"] = self.tipo
        return kwargs

    def form_valid(self, form):
        try:
            registrar_movimiento(
                producto=self.producto,
                tipo=self.tipo,
                cantidad=form.cleaned_data["cantidad"],
                motivo=form.cleaned_data["motivo"],
                nota=form.cleaned_data["nota"],
                usuario=self.request.user,
            )
        except ValidationError as exc:
            form.add_error(None, exc.message if hasattr(exc, "message") else exc)
            return self.form_invalid(form)

        messages.success(self.request, "Movimiento registrado.")
        return super().form_valid(form)


class ProductoEntradaView(ProductoMovimientoView):
    tipo = MovimientoStock.Tipo.ENTRADA
    titulo = "Registrar entrada"
    motivo_inicial = "Ingreso de stock"


class ProductoVentaView(ProductoMovimientoView):
    tipo = MovimientoStock.Tipo.SALIDA
    titulo = "Registrar venta"
    motivo_inicial = "Venta mostrador"


class AjusteStockView(LoginRequiredMixinBase, FormView):
    template_name = "inventario/ajuste_stock_form.html"
    form_class = AjusteStockForm
    success_url = reverse_lazy("producto_list")

    def dispatch(self, request, *args, **kwargs):
        self.producto = get_object_or_404(
            Producto.objects.select_related("categoria"),
            pk=kwargs["pk"],
        )
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        initial["nuevo_stock"] = self.producto.stock_actual
        initial["motivo"] = "Correccion manual"
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["producto"] = self.producto
        return context

    def form_valid(self, form):
        try:
            ajustar_stock(
                producto=self.producto,
                nuevo_stock=form.cleaned_data["nuevo_stock"],
                motivo=form.cleaned_data["motivo"],
                nota=form.cleaned_data["nota"],
                usuario=self.request.user,
            )
        except ValidationError as exc:
            form.add_error(None, exc.message if hasattr(exc, "message") else exc)
            return self.form_invalid(form)

        messages.success(self.request, "Stock ajustado.")
        return super().form_valid(form)


@login_required
def restock(request):
    productos = productos_para_restock()
    paginator = Paginator(productos, 80)
    page = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "inventario/restock.html",
        {"page_obj": page, "productos": page, "now": timezone.now()},
    )


@login_required
def restock_pdf(request):
    productos = list(productos_para_restock())
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="restock-scsp.pdf"'

    doc = SimpleDocTemplate(
        response,
        pagesize=A4,
        rightMargin=28,
        leftMargin=28,
        topMargin=28,
        bottomMargin=28,
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph("Pedido de restock - SCSP", styles["Title"]),
        Paragraph("Productos activos en o bajo su stock minimo.", styles["Normal"]),
        Spacer(1, 12),
    ]
    data = [["Categoria", "Producto", "Stock", "Minimo", "Sugerido"]]
    for producto in productos:
        data.append(
            [
                producto.categoria.nombre,
                producto.nombre,
                str(producto.stock_actual),
                str(producto.stock_minimo),
                str(producto.cantidad_sugerida),
            ]
        )

    if len(data) == 1:
        data.append(["", "No hay productos para restock.", "", "", ""])

    table = Table(data, colWidths=[105, 230, 45, 45, 55], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d1d5db")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f9fafb")),
            ]
        )
    )
    story.append(table)
    doc.build(story)
    return response
