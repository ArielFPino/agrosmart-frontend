from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User

class InventarioFrontendTest(TestCase):

    def setUp(self):
        # Creamos un usuario de prueba en la base de datos temporal
        self.usuario = User.objects.create_user(
            username='usuario_test', 
            password='password_seguro123'
        )

    def test_vista_inventario_carga_correctamente(self):
        url = reverse('inventario') # Ajusta el nombre si tu path en urls.py usa otro name
        
        # --- LA MAGIA ---
        # Simulamos que el usuario inicia sesión correctamente
        self.client.login(username='usuario_test', password='password_seguro123')
        
        # Ahora que está logueado, intentamos acceder a la vista
        respuesta = self.client.get(url)
        
        # Evaluamos que ahora sí responda exitosamente (HTTP 200 OK) sin redirigir
        self.assertEqual(respuesta.status_code, 200)
        
        # Comprobamos que use la plantilla HTML correcta
        self.assertTemplateUsed(respuesta, 'inventario.html')