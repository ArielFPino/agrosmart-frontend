import requests

# Base de la URL apuntando al puerto correcto de Spring Boot
API_BASE_URL = "http://127.0.0.1:8090/api"

def obtener_inventario_api():
    """Trae el inventario desde Spring Boot"""
    url = f"{API_BASE_URL}/inventario"
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            return response.json()
        return []
    except requests.exceptions.RequestException as e:
        print(f"Error conectando al inventario: {e}")
        return []

def obtener_productos():
    """Trae el catálogo maestro de productos desde Spring Boot"""
    url = f"{API_BASE_URL}/productos"  
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            return response.json()
        return []
    except requests.exceptions.RequestException as e:
        print(f"Error conectando a productos: {e}")
        return []