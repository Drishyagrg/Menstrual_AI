from django.db import models
from apps.users.models import UserProfile
from datetime import date


class CycleRecord(models.Model):
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE)
    start_date = models.DateField()
    end_date = models.DateField()
    
    flow_intensity = models.CharField(max_length=20, choices=[
        ("light", "Light"),
        ("medium", "Medium"),
        ("heavy", "Heavy"),
    ])
    symptoms = models.JSONField(default= dict, blank=True) # store mood, headaches, cramps, etc
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_date"]  

    def __str__(self):
        return f"{self.user.user.username}'s cycle from {self.start_date} to {self.end_date}"




class DailyLog(models.Model):
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE)
    log_date = models.DateField(default=date.today)
    mood = models.CharField(max_length=20, choices=[
        ("happy", "Happy"),
        ("neutral", "Neutral"),
        ("low", "Low"),
        ("sad", "Sad"),
        ("irritable", "Irritable"),
    ])
    energy = models.IntegerField(default=5)  # scale 1-10
    symptoms = models.JSONField(default=dict, blank=True)  # headache, cramps etc.
    notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.user.user.username} log {self.log_date}"
