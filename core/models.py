from django.db import models
from django.contrib.auth.models import User

class Producto(models.Model):
    nombre = models.CharField(max_length=100)
    precio = models.IntegerField()

    def __str__(self):
        return self.nombre

class Sucursal(models.Model):
    nombre = models.CharField(max_length=100)
    ciudad = models.CharField(max_length=100)

    def __str__(self):
        return self.nombre

class Inventario(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    sucursal = models.ForeignKey(Sucursal, on_delete=models.CASCADE)
    cantidadDisponible = models.IntegerField()
    ubicacionAlmacen = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.producto.nombre} - {self.sucursal.nombre}"

# --- NUEVO MODELO PARA EL HISTORIAL Y REPORTE DE COMPRAS ---

class TransaccionWebpay(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    buy_order = models.CharField(max_length=50, unique=True)
    session_id = models.CharField(max_length=50)
    monto = models.IntegerField()
    fecha_transaccion = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=20)
    detalle_items = models.TextField(blank=True, null=True)
    tarjeta_ultimos_digitos = models.CharField(max_length=4, blank=True, null=True)
    tipo_pago = models.CharField(max_length=50, blank=True, null=True)

    def __str__(self):
        return f"Orden {self.buy_order} - {self.estado}"