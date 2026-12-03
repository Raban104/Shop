from django.db import models
from django.contrib.auth.models import User


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    full_name = models.CharField(max_length=150)
    mobile = models.CharField(max_length=20)
    plain_password = models.CharField(max_length=128, blank=True)

    def __str__(self):
        return f"{self.full_name} ({self.user.username})"