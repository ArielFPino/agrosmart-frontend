from django.shortcuts import render, redirect
from django.urls import reverse
from django.contrib.auth.decorators import login_required, user_passes_test
from django.utils import timezone
import random
import requests  


from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group

# Importaciones de tus servicios internos
from .models import TransaccionWebpay
from .services.api_service import obtener_productos, obtener_inventario_api

# Importaciones para Transbank Webpay Plus (SDK 3.0+)
from transbank.webpay.webpay_plus.transaction import Transaction
from transbank.common.options import WebpayOptions
from transbank.common.integration_commerce_codes import IntegrationCommerceCodes
from transbank.common.integration_api_keys import IntegrationApiKeys
from transbank.common.integration_type import IntegrationType

# --- Funciones Auxiliares de Verificación de Roles ---

def es_administrador(user):
    """Retorna True si el usuario pertenece al grupo Administrador o es superusuario"""
    return user.groups.filter(name='Administrador').exists() or user.is_superuser

def es_bodeguero_o_admin(user):
    """Retorna True si el usuario es Administrador, Bodeguero o superusuario"""
    return user.groups.filter(name__in=['Bodeguero', 'Administrador']).exists() or user.is_superuser


# --- Vista para Registro de Clientes Nuevos ---

def registro_cliente(request):
    """Permite el registro público de clientes normales asignándoles el rol de 'Cliente' de forma automática"""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Se busca o crea el grupo 'Cliente' de manera segura
            grupo_cliente, created = Group.objects.get_or_create(name='Cliente')
            user.groups.add(grupo_cliente)
            
            messages.success(request, '¡Tu cuenta ha sido creada exitosamente! Ya puedes iniciar sesión.')
            return redirect('login')
    else:
        form = UserCreationForm()
    return render(request, 'registro.html', {'form': form})


# --- Vistas Originales de AgroSmart con Control de Roles ---

def home(request):
    return render(request, 'home.html')

@login_required
@user_passes_test(es_administrador, login_url='productos', redirect_field_name=None)
def dashboard(request):
    """Solo el Administrador tiene autorización para interactuar con las gráficas de analítica"""
    return render(request, 'dashboard.html')

@login_required
@user_passes_test(es_bodeguero_o_admin, login_url='productos', redirect_field_name=None)
def inventario(request):
    """Solo Administradores y Bodegueros pueden supervisar y filtrar el listado del inventario"""
    datos_inventario = obtener_inventario_api() 
    inventario_filtrado = []

    if not datos_inventario or not isinstance(datos_inventario, list):
        return render(request, 'inventario.html', {'inventario': []})

    for item in datos_inventario:
        if item is None:
            continue

        if 'producto' in item:
            producto_anidado = item.get('producto')
        else:
            if 'nombre' in item or 'codigoProducto' in item:
                producto_anidado = item
                item = {
                    'producto': producto_anidado,
                    'idSucursal': item.get('idSucursal', 1),
                    'cantidadDisponible': item.get('stock', 0)
                }
            else:
                producto_anidado = None

        if not producto_anidado:
            continue
            
        id_suc = item.get('idSucursal')
        item['nombre_sucursal'] = "Bodega Central" if id_suc == 1 else f"Sucursal {id_suc}" if id_suc else "Sin Asignar"
        
        inventario_filtrado.append(item)

    return render(request, 'inventario.html', {
        'inventario': inventario_filtrado
    })


@login_required
@user_passes_test(es_bodeguero_o_admin, login_url='inventario', redirect_field_name=None)
def editar_producto(request, producto_id):
    """Solo Administradores y Bodegueros pueden actualizar existencias e información técnica"""
    url_api = f'http://localhost:8090/api/productos/{producto_id}'
    
    producto_actual = {}
    try:
        res = requests.get(url_api, timeout=5)
        if res.status_code == 200:
            producto_actual = res.json()
        else:
            messages.error(request, 'El insumo no se localiza en los registros actuales.')
            return redirect('inventario')
    except requests.exceptions.RequestException:
        messages.error(request, 'No se pudo conectar con el servidor central para leer el artículo.')
        return redirect('inventario')
        
    if request.method == 'POST':
        precio_clp_ingresado = request.POST.get('precioBaseClp')
        estado_activo = 'activo' in request.POST or request.POST.get('activo') == 'true'

        datos_producto = {
            'nombre': request.POST.get('nombre'),
            'categoria': request.POST.get('categoria'),
            'descripcion': request.POST.get('descripcion'),
            'stock': request.POST.get('stock'),       
            'pesoKg': request.POST.get('peso_kg') or 0.0,
            'precioClp': precio_clp_ingresado,
            'activo': estado_activo  
        }

        imagen = request.FILES.get('imagenArchivo')
        if imagen:
            archivos = {'imagenArchivo': (imagen.name, imagen.read(), imagen.content_type)}
        else:
            archivos = {'imagenArchivo': (None, b'', 'application/octet-stream')}

        try:
            respuesta = requests.put(url_api, data=datos_producto, files=archivos, timeout=8)
            if respuesta.status_code in [200, 201]:
                messages.success(request, '📦 Existencias y datos actualizados de forma centralizada.')
                return redirect('inventario')
            else:
                messages.error(request, f'La API de Java rechazó el cambio. Código: {respuesta.status_code}')
        except requests.exceptions.RequestException as e:
            messages.error(request, f'Error de enlace con la base de datos Spring Boot: {e}')

    return render(request, 'editar_producto.html', {'producto': producto_actual})


@login_required
@user_passes_test(es_administrador, login_url='productos', redirect_field_name=None)
def crear_producto(request):
    """Solo el rol Administrador está autorizado para inyectar nuevos insumos al catálogo global"""
    if request.method == 'POST':
        precio_clp_ingresado = request.POST.get('precio_base_clp')
        precio_usd_calculado = 0.0

        if precio_clp_ingresado:
            try:
                url_cotizacion = 'http://localhost:8090/api/productos/cotizacion/dolar'
                res_dolar = requests.get(url_cotizacion, timeout=5)
                
                if res_dolar.status_code == 200:
                    tasa_cambio = float(res_dolar.json())
                else:
                    tasa_cambio = 935.0 
                
                precio_usd_calculado = float(precio_clp_ingresado) / tasa_cambio
            except Exception as e:
                print(f"Error calculando la divisa: {e}")
                tasa_cambio = 935.0
                precio_usd_calculado = float(precio_clp_ingresado) / tasa_cambio

        datos_producto = {
            'codigoProducto': request.POST.get('codigo_producto'),
            'nombre': request.POST.get('nombre'),
            'categoria': request.POST.get('categoria'),
            'descripcion': request.POST.get('descripcion'), 
            'precioBaseUsd': round(precio_usd_calculado, 2), 
            'stock': request.POST.get('stock'),
            'activo': True
        }

        imagen = request.FILES.get('imagen_archivo')
        archivos = {}
        if imagen:
            archivos = {'imagenArchivo': (imagen.name, imagen.read(), imagen.content_type)}

        url_api_java = 'http://localhost:8090/api/productos'
        
        try:
            respuesta = requests.post(url_api_java, data=datos_producto, files=archivos)
            if respuesta.status_code in [200, 201]:
                messages.success(request, 'Producto guardado exitosamente en Java.')
                return redirect('dashboard')
            else:
                messages.error(request, f'Error al guardar en la API. Código: {respuesta.status_code}')
        except requests.exceptions.RequestException as e:
            messages.error(request, 'No se pudo conectar con Spring Boot. ¿Está encendido?')

    return render(request, 'dashboard.html')


def productos(request):
    """Público y visible para todos los roles (Clientes, Bodegueros y Administradores)"""
    lista_productos = obtener_productos()
    productos_activos = []
    
    if not lista_productos or not isinstance(lista_productos, list):
        return render(request, 'productos.html', {'productos': []})
    
    for p in lista_productos:
        if not p:
            continue
        estado_activo = p.get('activo')
        
        if estado_activo is False or str(estado_activo).lower() == 'false':
            continue
            
        productos_activos.append(p)
    
    return render(request, 'productos.html', {
        'productos': productos_activos
    })


# --- Vistas para el Carrito NATIVO (Accesible para todos los usuarios autenticados) ---

@login_required
def agregar_al_carrito(request, producto_id, nombre, precio):
    carrito = request.session.get('carrito', {})
    id_str = str(producto_id)
    
    if id_str not in carrito:
        carrito[id_str] = {
            'producto_id': producto_id,
            'nombre': nombre,
            'precio': float(precio),
            'amount': 1
        }
        messages.success(request, f"{nombre} añadido al carrito.")
    else:
        carrito[id_str]['amount'] += 1
        messages.success(request, f"Se aumentó la cantidad de {nombre}.")
        
    request.session['carrito'] = carrito
    request.session.modified = True
    return redirect('productos') 

@login_required
@user_passes_test(es_administrador, login_url='productos', redirect_field_name=None)
def registro_bodeguero(request):
    """Permite al Administrador registrar nuevos bodegueros para la empresa"""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Buscamos el grupo Bodeguero y se lo asignamos
            grupo_bodeguero, created = Group.objects.get_or_create(name='Bodeguero')
            user.groups.add(grupo_bodeguero)
            
            messages.success(request, f'¡Bodeguero "{user.username}" registrado con éxito!')
            return redirect('dashboard') # O a donde listes el personal
    else:
        form = UserCreationForm()
    return render(request, 'registro_bodeguero.html', {'form': form})
@login_required
@user_passes_test(es_administrador, login_url='productos', redirect_field_name=None)
def informe_compras(request):
    """Genera un reporte consolidado de las compras locales en Django"""
    # 🌟 Consultamos la BD local
    transacciones_db = TransaccionWebpay.objects.all().order_by('-fecha_transaccion')
    
    compras = []
    total_recaudado = 0
    ticket_promedio = 0
    
    for tx in transacciones_db:
        compras.append({
            'buy_order': tx.buy_order,
            'fecha': tx.fecha_transaccion.strftime('%Y-%m-%d %H:%M'),
            'cliente': tx.usuario.username if tx.usuario else 'Anónimo',
            'detalle': tx.detalle_items,
            'metodo': f"{tx.tipo_pago} (**** {tx.tarjeta_ultimos_digitos})",
            'monto': tx.monto,
            'estado': tx.estado
        })

    # Calculamos totales sobre los autorizados exitosamente
    compras_exitosas = [c for c in compras if c['estado'] == 'AUTHORIZED']
    total_recaudado = sum(c['monto'] for c in compras_exitosas)
    
    if compras_exitosas:
        ticket_promedio = total_recaudado / len(compras_exitosas)

    return render(request, 'informe_compras.html', {
        'compras': compras,
        'total_recaudado': total_recaudado,
        'cantidad_transacciones': len(compras),
        'ticket_promedio': ticket_promedio
    })
@login_required
@user_passes_test(es_administrador, login_url='inventario', redirect_field_name=None)
def eliminar_producto_completo(request, producto_id):
    """Acción crítica de borrado lógico restringida exclusivamente para Administradores"""
    url_api = f'http://localhost:8090/api/productos/{producto_id}'
    
    try:
        respuesta = requests.delete(url_api, timeout=5)
        if respuesta.status_code in [200, 204]:
            messages.success(request, '🗑️ El producto ha sido dado de baja y removido del inventario.')
        else:
            messages.error(request, f'La API no procesó la baja de forma correcta. Código: {respuesta.status_code}')
    except requests.exceptions.RequestException as e:
        messages.error(request, f'Error de comunicación con el servidor central: {e}')
        
    return redirect('inventario')


@login_required
def actualizar_carrito(request, producto_id):
    if request.method == "POST":
        accion = request.POST.get("accion")  
        carrito = request.session.get('carrito', {})
        id_str = str(producto_id)
        
        if id_str in carrito:
            cantidad_actual = carrito[id_str]['amount']
            
            if accion == "restar":
                nueva_cantidad = cantidad_actual - 1
                if nueva_cantidad <= 0:
                    del carrito[id_str]
                    messages.success(request, "Producto removido del pedido.")
                else:
                    carrito[id_str]['amount'] = nueva_cantidad
                    messages.success(request, "Cantidad actualizada.")
                    
            elif accion == "sumar":
                url_api = f'http://localhost:8090/api/productos/{producto_id}'
                try:
                    res = requests.get(url_api, timeout=4)
                    if res.status_code == 200:
                        producto_backend = res.json()
                        stock_maximo = int(producto_backend.get("stock", 0))
                        
                        if cantidad_actual >= stock_maximo:
                            messages.error(request, f"No puedes agregar más. El stock máximo es de {stock_maximo} unidades.")
                        else:
                            carrito[id_str]['amount'] = cantidad_actual + 1
                            messages.success(request, "Cantidad incrementada.")
                    else:
                        messages.error(request, "No se pudo verificar el stock con el inventario central.")
                except requests.exceptions.RequestException:
                    messages.error(request, "Error de comunicación con Spring Boot para validar stock.")
            
            request.session['carrito'] = carrito
            request.session.modified = True
            
    return redirect('ver_carrito')


@login_required
def eliminar_del_carrito(request, producto_id):
    carrito = request.session.get('carrito', {})
    id_str = str(producto_id)
    
    if id_str in carrito:
        del carrito[id_str]
        request.session['carrito'] = carrito
        request.session.modified = True
        messages.success(request, "Insumo removido del carrito de compras.")
        
    return redirect('ver_carrito')


def ver_carrito(request):
    carrito_sesion = request.session.get('carrito', {})
    total_clp = sum(item['precio'] * item['amount'] for item in carrito_sesion.values())
    
    return render(request, 'carrito.html', {
        'carrito_items': carrito_sesion,
        'total_clp': total_clp
    })


# --- Pasarela de Pagos ---

@login_required
def iniciar_pago_webpay(request):
    carrito_sesion = request.session.get('carrito', {})
    total = int(sum(item['precio'] * item['amount'] for item in carrito_sesion.values()))
    
    if total <= 0:
        return redirect('ver_carrito')

    buy_order = str(random.randint(100000, 999999))
    session_id = request.session.session_key or str(random.randint(100000, 999999))
    
    try:
        return_url = request.build_absolute_uri(reverse('retorno_webpay'))
    except:
        return_url = request.build_absolute_uri('/webpay/retorno/')

    options = WebpayOptions(
        IntegrationCommerceCodes.WEBPAY_PLUS, 
        IntegrationApiKeys.WEBPAY, 
        IntegrationType.TEST
    )
    tx = Transaction(options)
    
    try:
        response = tx.create(buy_order, session_id, total, return_url)
        return render(request, 'redirigir_webpay.html', {
            'url': response.get('url') if isinstance(response, dict) else response.url,
            'token': response.get('token') if isinstance(response, dict) else response.token
        })
    except Exception as e:
        print(f"Error al conectar con Webpay: {e}")
        return render(request, 'carrito.html', {
            'carrito_items': carrito_sesion, 
            'total_clp': total, 
            'error': 'No se pudo conectar con la pasarela.'
        })


@login_required
def retorno_webpay(request):
    token = request.POST.get("token_ws") or request.GET.get("token_ws")
    
    if not token:
        return render(request, 'pago_fallido.html', {'error': 'Transacción cancelada por el usuario.'})
        
    options = WebpayOptions(
        IntegrationCommerceCodes.WEBPAY_PLUS, 
        IntegrationApiKeys.WEBPAY, 
        IntegrationType.TEST
    )
    tx = Transaction(options)
    
    try:
        result = tx.commit(token)
        status = result.get('status') if isinstance(result, dict) else getattr(result, 'status', None)

        # Capturar datos para el historial
        buy_order = result.get('buy_order') if isinstance(result, dict) else getattr(result, 'buy_order', 'N/A')
        session_id = result.get('session_id') if isinstance(result, dict) else getattr(result, 'session_id', 'N/A')
        amount = result.get('amount') if isinstance(result, dict) else getattr(result, 'amount', 0)
        card_detail = result.get('card_detail', {}).get('card_number') if isinstance(result, dict) else getattr(getattr(result, 'card_detail', None), 'card_number', 'N/A')
        payment_type = result.get('payment_type_code') if isinstance(result, dict) else getattr(result, 'payment_type_code', 'N/A')

        # Traducir tipo de pago
        metodo_pago = "Crédito" if payment_type in ['VN', 'VC', 'SI', 'S2', 'NC'] else "Débito / Redcompra" if payment_type == 'VD' else payment_type

        carrito_sesion = request.session.get('carrito', {})
        detalle_compra = ", ".join([f"{item['nombre']} (x{item['amount']})" for item in carrito_sesion.values()])

        # 🌟 NUEVO: Guardar en la Base de Datos de Django
        TransaccionWebpay.objects.create(
            usuario=request.user,
            buy_order=buy_order,
            session_id=session_id,
            monto=amount,
            estado=status,
            detalle_items=detalle_compra,
            tarjeta_ultimos_digitos=card_detail,
            tipo_pago=metodo_pago
        )

        if status == 'AUTHORIZED':
            # --- Aquí se mantiene tu código exacto de descuento de stock de Spring Boot ---
            for id_str, item in carrito_sesion.items():
                producto_id = item.get('producto_id')
                amount_comprada = int(item.get('amount', 0))
                url_api = f'http://localhost:8090/api/productos/{producto_id}'
                
                try:
                    res_get = requests.get(url_api, timeout=4)
                    if res_get.status_code == 200:
                        producto_backend = res_get.json()
                        stock_actual = int(producto_backend.get("stock", 0))
                        nuevo_stock = max(0, stock_actual - amount_comprada)
                        
                        datos_actualizacion = {
                            'nombre': producto_backend.get('nombre'),
                            'categoria': producto_backend.get('categoria'),
                            'descripcion': producto_backend.get('descripcion'),
                            'stock': nuevo_stock,                                                                                                                                                                                                                                
                            'pesoKg': producto_backend.get('pesoKg') or 0.0,
                            'precioClp': producto_backend.get('precioClp'),
                            'activo': producto_backend.get('activo')
                        }
                        
                        archivos = {'imagenArchivo': (None, b'', 'application/octet-stream')}
                        requests.put(url_api, data=datos_actualizacion, files=archivos, timeout=5)
                        
                except requests.exceptions.RequestException as e:
                    print(f"Error crítico al descontar stock del producto {producto_id}: {e}")
            # --------------------------------------------------------------------------------

            if 'carrito' in request.session:
                request.session['carrito'] = {}
                request.session.modified = True
                
            return render(request, 'pago_exitoso.html', {'result': result})
        else:
            return render(request, 'pago_fallido.html', {'result': result})
            
    except Exception as e:
        print(f"Error al confirmar el token: {e}")
        return render(request, 'pago_fallido.html', {'error': 'Error al confirmar la transacción.'})