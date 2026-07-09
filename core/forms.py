# core/forms.py
from django import formats
from django.contrib.auth.models import User, Group
from django.contrib.auth.forms import UserCreationForm

class RegistroClienteForm(UserCreationForm):
    # Puedes añadir campos extra aquí si lo requieres (ej: email obligatorio)
    class Meta(UserCreationForm.Meta):
        model = User
        fields = UserCreationForm.Meta.fields + ('email',)

    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            # Asignar automáticamente al grupo "Cliente"
            grupo_cliente, created = Group.objects.get_or_create(name='Cliente')
            user.groups.add(grupo_cliente)
        return user