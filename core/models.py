from django.db import models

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
    # Cambia esta línea quitando el placeholder:
    ubicacionAlmacen = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.producto.nombre} - {self.sucursal.nombre}"