from django.db import models
from apps.users.models import UserProfile
from datetime import date


class CycleRecord(models.Model):
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name="cycles")
    start_date = models.DateField()
    end_date = models.DateField()
    flow_intensity = models.CharField(max_length=20, choices=[
        ("light", "Light"),
        ("medium", "Medium"),
        ("heavy", "Heavy"),
    ])
    symptoms = models.JSONField(default=dict, blank=True)
    prediction_id = models.IntegerField(null=True, blank=True)  # FK ref to Prediction (loose)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_date"]

    def __str__(self):
        return f"{self.user.user.username}'s cycle from {self.start_date} to {self.end_date}"


class DailyLog(models.Model):
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name="daily_logs")
    log_date = models.DateField(default=date.today)
    mood = models.CharField(max_length=20, choices=[
        ("happy", "Happy"),
        ("neutral", "Neutral"),
        ("low", "Low"),
        ("sad", "Sad"),
        ("irritable", "Irritable"),
    ], blank=True, null=True)
    energy = models.IntegerField(default=5)   # scale 1-10
    intensity = models.IntegerField(default=0)  # pain/symptom intensity scale 1-10
    symptoms = models.JSONField(default=dict, blank=True)
    notes = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ["-log_date"]
        unique_together = ("user", "log_date")

    def __str__(self):
        return f"{self.user.user.username} log {self.log_date}"


class Prediction(models.Model):
    """Stores each prediction result for a user — matches ER diagram."""
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name="predictions")
    predicted_cycle_length = models.FloatField()
    predicted_next_start_date = models.DateField()
    lower_confidence_bound = models.FloatField()
    upper_confidence_bound = models.FloatField()
    mae = models.FloatField(null=True, blank=True)
    rmse = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Prediction for {self.user.user.username} → {self.predicted_next_start_date}"


class ModelMetrics(models.Model):
    """Tracks model evaluation metrics per prediction — matches ER diagram."""
    prediction = models.OneToOneField(Prediction, on_delete=models.CASCADE, related_name="metrics")
    mae = models.FloatField()
    rmse = models.FloatField()
    training_data_size = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Metrics for prediction {self.prediction.id}"


class Reminder(models.Model):
    """Reminder records linked to predictions — matches ER diagram."""
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name="reminders")
    prediction = models.ForeignKey(Prediction, on_delete=models.CASCADE, related_name="reminders")
    reminder_text = models.TextField()
    reminder_date = models.DateField()
    status = models.CharField(max_length=20, choices=[
        ("pending", "Pending"),
        ("sent", "Sent"),
        ("dismissed", "Dismissed"),
    ], default="pending")

    def __str__(self):
        return f"Reminder for {self.user.user.username} on {self.reminder_date}"


class Suggestion(models.Model):
    """Personalized suggestions — matches ER diagram."""
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name="suggestions")
    suggestion_text = models.TextField()
    suggestion_type = models.CharField(max_length=50, choices=[
        ("lifestyle", "Lifestyle"),
        ("symptom", "Symptom"),
        ("cycle", "Cycle"),
        ("mood", "Mood"),
    ])
    generated_date = models.DateField(auto_now_add=True)

    def __str__(self):
        return f"{self.suggestion_type} suggestion for {self.user.user.username}"


class ChatMessage(models.Model):
    """Chat history — matches ER diagram."""
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name="chat_messages")
    user_message = models.TextField()
    system_response = models.TextField()
    intent = models.CharField(max_length=50, blank=True, null=True)  # Detected intent for context memory
    confidence_score = models.FloatField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"Chat with {self.user.user.username} at {self.timestamp}"


class EmotionalState(models.Model):
    """
    Emotional State Classification — Rule-Based (no ML).
    Stores classification results from the pure rule-based engine.
    Input: cycle_day + user-selected emotions
    Output: state + subtype + suggestion
    """
    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name="emotional_states")
    log_date = models.DateField(default=date.today)
    cycle_day = models.IntegerField()
    selected_emotions = models.JSONField(default=list, blank=True)
    predicted_state = models.CharField(max_length=20)
    subtype = models.CharField(max_length=50, blank=True, default="")
    confidence_level = models.CharField(max_length=10, choices=[
        ("high", "High"),
        ("medium", "Medium"),
        ("low", "Low"),
    ], default="low")
    suggestion = models.TextField(blank=True, default="")
    note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-log_date"]
        unique_together = ("user", "log_date")

    def __str__(self):
        return f"{self.user.user.username} emotional state: {self.predicted_state} on {self.log_date}"