# core/carrito.py

class Carrito:
    def __init__(self, request):
        self.request = request
        self.session = request.session
        carrito = self.session.get("carrito")
        if not carrito:
            carrito = self.session["carrito"] = {}
        self.carrito = carrito

    def agregar(self, producto_id, nombre, precio):
        id_prod = str(producto_id)
        if id_prod not in self.carrito.keys():
            self.carrito[id_prod] = {
                "id": producto_id,
                "nombre": nombre,
                "precio": float(precio),
                "cantidad": 1,
            }
        else:
            self.carrito[id_prod]["cantidad"] += 1
        self.guardar()

    def guardar(self):
        self.session["carrito"] = self.carrito
        self.session.modified = True

    def total_clp(self):
        return sum(item["precio"] * item["cantidad"] for item in self.carrito.values())