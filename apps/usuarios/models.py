from django.db import models

# Create your models here.
from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    email = models.EmailField(
        unique=True,
        verbose_name="E-mail"
    )

    telefone = models.CharField(
        max_length=20,
        blank=True,
        verbose_name="Telefone"
    )

    
        

    class Meta:
        verbose_name = "Usuário"
        verbose_name_plural = "Usuários"
        ordering = ["username"]

    def __str__(self):
        return self.get_full_name() or self.username