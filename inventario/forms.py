from django import forms
from django.db.models import Q

from .models import Categoria, MovimientoStock, Producto


class FormControlMixin:
    def _apply_control_class(self):
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "check-control"
                continue
            current = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = (current + " control").strip()


class CategoriaForm(FormControlMixin, forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ["nombre", "orden", "activa"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_control_class()


class ProductoForm(FormControlMixin, forms.ModelForm):
    class Meta:
        model = Producto
        fields = ["categoria", "nombre", "precio", "stock_actual", "stock_minimo", "activo"]
        widgets = {
            "precio": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
            "stock_actual": forms.NumberInput(attrs={"min": "0"}),
            "stock_minimo": forms.NumberInput(attrs={"min": "0"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_control_class()
        categorias = Categoria.objects.filter(activa=True)
        if self.instance and self.instance.categoria_id:
            categorias = Categoria.objects.filter(
                Q(activa=True) | Q(pk=self.instance.categoria_id)
            )
        self.fields["categoria"].queryset = categorias.order_by("orden", "nombre")


class MovimientoForm(FormControlMixin, forms.Form):
    producto = forms.ModelChoiceField(
        queryset=Producto.objects.none(),
        label="Producto",
    )
    tipo = forms.ChoiceField(
        choices=(
            (MovimientoStock.Tipo.ENTRADA, "Entrada"),
            (MovimientoStock.Tipo.SALIDA, "Venta"),
        ),
        label="Tipo",
    )
    cantidad = forms.IntegerField(min_value=1, label="Cantidad")
    motivo = forms.CharField(max_length=160, label="Motivo")
    nota = forms.CharField(
        required=False,
        label="Nota",
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, producto=None, tipo=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["producto"].queryset = Producto.objects.filter(
            activo=True,
            categoria__activa=True,
        ).select_related("categoria")
        if producto is not None:
            self.fields["producto"].queryset = Producto.objects.filter(pk=producto.pk)
            self.fields["producto"].initial = producto
            self.fields["producto"].widget = forms.HiddenInput()
        if tipo is not None:
            self.fields["tipo"].initial = tipo
            self.fields["tipo"].widget = forms.HiddenInput()
        self._apply_control_class()

    def clean(self):
        cleaned = super().clean()
        producto = cleaned.get("producto")
        tipo = cleaned.get("tipo")
        cantidad = cleaned.get("cantidad")
        if producto and tipo == MovimientoStock.Tipo.SALIDA and cantidad is not None:
            if cantidad > producto.stock_actual:
                raise forms.ValidationError(
                    "La venta no puede ser mayor que el stock disponible."
                )
        return cleaned


class VentaMasivaForm(FormControlMixin, forms.Form):
    nota = forms.CharField(
        required=False,
        label="Nota",
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_control_class()


class VentaLineaForm(FormControlMixin, forms.Form):
    producto = forms.ModelChoiceField(
        queryset=Producto.objects.none(),
        label="Producto",
        required=False,
    )
    cantidad = forms.IntegerField(min_value=1, label="Cantidad", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["producto"].queryset = Producto.objects.filter(
            activo=True,
            categoria__activa=True,
        ).select_related("categoria")
        self._apply_control_class()

    def clean(self):
        cleaned = super().clean()
        producto = cleaned.get("producto")
        cantidad = cleaned.get("cantidad")
        if producto is None and cantidad is None:
            return cleaned
        if producto is None or cantidad is None:
            raise forms.ValidationError(
                "Complete producto y cantidad, o deje la fila vacía."
            )
        if cantidad > producto.stock_actual:
            raise forms.ValidationError(
                "La venta no puede ser mayor que el stock disponible."
            )
        return cleaned


class AjusteStockForm(FormControlMixin, forms.Form):
    nuevo_stock = forms.IntegerField(min_value=0, label="Stock correcto")
    motivo = forms.CharField(max_length=160, label="Motivo")
    nota = forms.CharField(
        required=False,
        label="Nota",
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_control_class()
