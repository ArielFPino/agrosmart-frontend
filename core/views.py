from django.shortcuts import render, redirect
from django.urls import reverse
from django.contrib.auth.decorators import login_required
import random

# Importaciones de tus servicios internos
from .services.api_service import obtener_productos, obtener_inventario_api
from .carrito import Carrito

# Importaciones para Transbank Webpay Plus (SDK 3.0+)
from transbank.webpay.webpay_plus.transaction import Transaction
from transbank.common.options import WebpayOptions
from transbank.common.integration_commerce_codes import IntegrationCommerceCodes
from transbank.common.integration_api_keys import IntegrationApiKeys
from transbank.common.integration_type import IntegrationType

# --- Vistas Originales de AgroSmart ---

def home(request):
    return render(request, 'home.html')

def dashboard(request):
    return render(request, 'dashboard.html')

@login_required
def inventario(request):
    """Consumimos la lista completa de inventario y la cruzamos con los productos"""
    datos_inventario = obtener_inventario_api() 
    lista_productos = obtener_productos() # Traemos también el catálogo

    # Creamos un diccionario para buscar rápido el nombre del producto por su ID
    # Quedará algo así: {1: 'Fertilizante Nitro', 4: 'Semilla Maíz Híbrido F1'}
    nombres_productos = { p['idProducto']: p['nombre'] for p in lista_productos }

    # Enriquecemos (cruzamos) los datos del inventario antes de mandarlos al HTML
    for item in datos_inventario:
        id_prod = item.get('idProducto')
        id_suc = item.get('idSucursal')
        
        # Le inyectamos una nueva variable con el nombre real
        item['nombre_producto'] = nombres_productos.get(id_prod, f"Producto {id_prod}")
        
        # Como probablemente aún no tenemos un mantenedor de sucursales, lo nombramos dinámicamente
        item['nombre_sucursal'] = "Bodega Central" if id_suc == 1 else f"Sucursal {id_suc}"

    return render(request, 'inventario.html', {
        'inventario': datos_inventario
    })

def productos(request):
    """Consumimos el catálogo de productos desde Spring Boot"""
    lista_productos = obtener_productos()
    return render(request, 'productos.html', {
        'productos': lista_productos
    })


# --- Nuevas Vistas para el Carrito y Pasarela de Pagos ---

def agregar_al_carrito(request, producto_id, nombre, precio):
    """Recibe los datos del producto y los guarda en la sesión de Django"""
    carrito = Carrito(request)
    carrito.agregar(producto_id=producto_id, nombre=nombre, precio=precio)
    return redirect('productos') 

def ver_carrito(request):
    """Renderiza la vista de la bandeja del carrito antes de pagar"""
    # Pasamos el carrito al contexto para que el HTML pueda leer el total_clp y sus items
    carrito = Carrito(request)
    return render(request, 'carrito.html', {'carrito': carrito})

def iniciar_pago_webpay(request):
    """Conecta con Transbank para iniciar la transacción"""
    carrito = Carrito(request)
    total = int(carrito.total_clp())
    
    if total <= 0:
        return redirect('ver_carrito')

    buy_order = str(random.randint(100000, 999999))
    session_id = request.session.session_key or str(random.randint(100000, 999999))
    
    try:
        return_url = request.build_absolute_uri(reverse('retorno_webpay'))
    except:
        return_url = request.build_absolute_uri('/webpay/retorno/')

    # Creamos las opciones explícitas con las credenciales de Integración
    options = WebpayOptions(
        IntegrationCommerceCodes.WEBPAY_PLUS, 
        IntegrationApiKeys.WEBPAY, 
        IntegrationType.TEST
    )
    tx = Transaction(options)
    
    try:
        response = tx.create(buy_order, session_id, total, return_url)
        return render(request, 'redirigir_webpay.html', {
            'url': response['url'],
            'token': response['token']
        })
    except Exception as e:
        print(f"Error al conectar con Webpay: {e}")
        return render(request, 'carrito.html', {'carrito': carrito, 'error': 'No se pudo conectar con la pasarela.'})

def retorno_webpay(request):
    """Recibe la respuesta del éxito o fracaso del pago"""
    token = request.POST.get("token_ws") or request.GET.get("token_ws")
    
    if not token:
        return render(request, 'pago_fallido.html', {'error': 'Transacción cancelada por el usuario.'})
        
    # Usamos las mismas opciones de Integración para confirmar
    options = WebpayOptions(
        IntegrationCommerceCodes.WEBPAY_PLUS, 
        IntegrationApiKeys.WEBPAY, 
        IntegrationType.TEST
    )
    tx = Transaction(options)
    
    try:
        result = tx.commit(token)

        if result.get('status') == 'AUTHORIZED':
            if 'carrito' in request.session:
                request.session['carrito'] = {}
                request.session.modified = True
                
            return render(request, 'pago_exitoso.html', {'result': result})
        else:
            return render(request, 'pago_fallido.html', {'result': result})
            
    except Exception as e:
        print(f"Error al confirmar el token: {e}")
        return render(request, 'pago_fallido.html', {'error': 'Error al confirmar la transacción.'})