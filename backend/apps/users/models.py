from django.db import models
from django.contrib.auth.models import User

class UserProfile(models.Model):
    """
    Extended user profile 
    Fields: user_id, username, email, password, date_joined (from User),
            plus: date_of_birth, height_cm, weight_kg, created_at
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="userprofile")
    date_of_birth = models.DateField(blank=True, null=True)
    height_cm = models.FloatField(blank=True, null=True)
    weight_kg = models.FloatField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.user.username