from django.urls import path
from django.contrib.auth import views as auth_views 
from . import views  # Conectado a views.py en la carpeta core

urlpatterns = [
    # Tus rutas principales
    path('', views.home, name='home'),
    path('productos/', views.productos, name='productos'),
    path('inventario/', views.inventario, name='inventario'),
    path('registro/', views.registro_cliente, name='registro_cliente'),
    path('dashboard/nuevo-bodeguero/', views.registro_bodeguero, name='registro_bodeguero'),
    path('dashboard/informe-compras/', views.informe_compras, name='informe_compras'),
    # 🌟 RUTA AGREGADA: Captura el ID dinámico para el formulario de edición del bodeguero
    path('inventario/editar/<int:producto_id>/', views.editar_producto, name='editar_producto'),
    path('inventario/eliminar/<int:producto_id>/', views.eliminar_producto_completo, name='eliminar_producto_completo'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('crear-producto/', views.crear_producto, name='crear_producto'),
    
    # Rutas del Carrito
    path('carrito/agregar/<str:producto_id>/<str:nombre>/<str:precio>/', views.agregar_al_carrito, name='agregar_al_carrito'),
    path('carrito/', views.ver_carrito, name='ver_carrito'),
    
    # 🌟 NUEVAS RUTAS INTERACTIVAS DEL CARRITO (Conectadas a la validación de stock en puerto 8090)
    path('carrito/actualizar/<int:producto_id>/', views.actualizar_carrito, name='actualizar_carrito'),
    path('carrito/eliminar/<int:producto_id>/', views.eliminar_del_carrito, name='eliminar_del_carrito'),
    
    # Rutas de Webpay Plus
    path('webpay/pagar/', views.iniciar_pago_webpay, name='iniciar_pago_webpay'),
    path('webpay/retorno/', views.retorno_webpay, name='retorno_webpay'),

    # --- Rutas de Autenticación Nativa ---
    path('login/', auth_views.LoginView.as_view(template_name='login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    
]