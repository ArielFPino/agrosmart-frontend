from django.urls import path
from django.contrib.auth import views as auth_views # IMPORTANTE
from . import views  # Aquí sí funciona, porque views.py está en la carpeta core

urlpatterns = [
    # Tus rutas principales
    path('', views.home, name='home'),
    path('productos/', views.productos, name='productos'),
    path('inventario/', views.inventario, name='inventario'),
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # Rutas del Carrito
    path('carrito/agregar/<str:producto_id>/<str:nombre>/<str:precio>/', views.agregar_al_carrito, name='agregar_al_carrito'),
    path('carrito/', views.ver_carrito, name='ver_carrito'),
    
    # Rutas de Webpay Plus
    path('webpay/pagar/', views.iniciar_pago_webpay, name='iniciar_pago_webpay'),
    path('webpay/retorno/', views.retorno_webpay, name='retorno_webpay'),

    # --- AGREGADO: Rutas de Autenticación Nativa ---
    path('login/', auth_views.LoginView.as_view(template_name='login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
]