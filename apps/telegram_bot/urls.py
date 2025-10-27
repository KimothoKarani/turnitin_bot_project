"""
URL Configuration for Telegram Bot
"""
from django.urls import path
from . import views

app_name = "telegram_bot"

urlpatterns = [
    # Webhook endpoint - Telegram sends updates here
    path("webhook/", views.telegram_webhook, name="webhook"),

    # Helper endpoints
    path("set-webhook/", views.set_webhook, name="set_webhook"),
    path("info/", views.bot_info, name="bot_info"),
]
