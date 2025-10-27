"""
Telegram Bot Models
"""
from django.db import models
from django.utils import timezone


class TelegramUser(models.Model):
    """Store Telegram user information"""
    telegram_id = models.BigIntegerField(unique=True, db_index=True)
    username = models.CharField(max_length=100, null=True, blank=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100, null=True, blank=True)
    language_code = models.CharField(max_length=10, default='en')
    is_blocked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Telegram User"
        verbose_name_plural = "Telegram Users"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.first_name} (@{self.username or self.telegram_id})"


class Document(models.Model):
    """Store uploaded documents"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    user = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name='documents'
    )
    file_name = models.CharField(max_length=255)
    file_size = models.IntegerField(help_text="Size in bytes")
    file_path = models.CharField(max_length=500)
    telegram_file_id = models.CharField(max_length=200)

    # Plagiarism check results
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )
    submission_id = models.CharField(
        max_length=100,
        null=True,
        blank=True
    )
    similarity_score = models.FloatField(null=True, blank=True)
    report_url = models.URLField(max_length=500, null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Document"
        verbose_name_plural = "Documents"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.file_name} - {self.get_status_display()}"

    def mark_processing(self):
        """Mark document as processing"""
        self.status = 'processing'
        self.submitted_at = timezone.now()
        self.save(update_fields=['status', 'submitted_at'])

    def mark_completed(self, score, report_url):
        """Mark document as completed with results"""
        self.status = 'completed'
        self.similarity_score = score
        self.report_url = report_url
        self.completed_at = timezone.now()
        self.save(update_fields=[
            'status',
            'similarity_score',
            'report_url',
            'completed_at'
        ])

    def mark_failed(self, error):
        """Mark document as failed with error message"""
        self.status = 'failed'
        self.error_message = str(error)
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'error_message', 'completed_at'])


class UserUsage(models.Model):
    """Track daily user usage for rate limiting"""
    user = models.ForeignKey(TelegramUser, on_delete=models.CASCADE)
    date = models.DateField(default=timezone.now)
    documents_submitted = models.IntegerField(default=0)

    class Meta:
        verbose_name = "User Usage"
        verbose_name_plural = "User Usage Stats"
        unique_together = ['user', 'date']

    def __str__(self):
        return f"{self.user.first_name} - {self.date}: {self.documents_submitted} docs"
