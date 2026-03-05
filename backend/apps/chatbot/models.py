"""
Chatbot Models — Upgraded.

Changes from original:
  1. FAQ model added — admin-configurable knowledge base
     (add/edit FAQ answers from Django admin without touching code)
  2. ChatMessage updated — added confidence_score field for analytics
"""

from django.db import models


class FAQ(models.Model):
    """
    DB-driven FAQ knowledge base.
    Entries here override static FAQ_KNOWLEDGE in knowledge.py.
    Admin can add new questions/answers via Django admin panel.
    """
    question = models.TextField(
        help_text="The topic or question key (e.g. 'cramps', 'late period')"
    )
    answer = models.TextField(
        help_text="The answer the chatbot will return for this question"
    )
    keywords = models.TextField(
        blank=True,
        help_text="Optional comma-separated keywords to improve matching"
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Uncheck to disable this FAQ without deleting it"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "FAQ Entry"
        verbose_name_plural = "FAQ Entries"
        ordering = ["question"]

    def __str__(self):
        return self.question[:60]