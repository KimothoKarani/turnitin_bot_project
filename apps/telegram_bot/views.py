"""
Telegram Bot Views - Webhook Handler
"""
import json
import logging
import asyncio
from asgiref.sync import async_to_sync
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters

from . import handlers

logger = logging.getLogger(__name__)

# Initialize bot application
application = None
event_loop = None


def get_event_loop():
    """Get or create a persistent event loop"""
    global event_loop
    if event_loop is None or event_loop.is_closed():
        event_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(event_loop)
    return event_loop


async def get_application():
    """Get or create bot application"""
    global application

    if application is None:
        application = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()

        # Add handlers
        application.add_handler(CommandHandler("start", handlers.handle_start_command))
        application.add_handler(CommandHandler("help", handlers.handle_help_command))
        application.add_handler(CommandHandler("check", handlers.handle_check_command))
        application.add_handler(CommandHandler("history", handlers.handle_history_command))
        application.add_handler(MessageHandler(filters.Document.ALL, handlers.handle_document_upload))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.handle_text_message))

        # Initialize the application
        await application.initialize()
        await application.start()

    return application


async def process_telegram_update(update_data):
    """Process a Telegram update asynchronously"""
    try:
        app = await get_application()
        update = Update.de_json(update_data, app.bot)
        await app.process_update(update)
    except Exception as e:
        logger.error(f"Error processing update: {e}", exc_info=True)
        raise


@csrf_exempt
@require_http_methods(["POST"])
def telegram_webhook(request):
    """
    Receive updates from Telegram via webhook
    """
    try:
        # Parse incoming update
        data = json.loads(request.body.decode("utf-8"))
        logger.info(f"Received Telegram update: {data}")

        if not settings.TELEGRAM_BOT_TOKEN:
            logger.error("TELEGRAM_BOT_TOKEN not configured")
            return JsonResponse({"error": "TELEGRAM_BOT_TOKEN not configured"}, status=500)

        # Get the persistent event loop and process update
        loop = get_event_loop()
        loop.run_until_complete(process_telegram_update(data))

        return JsonResponse({'status': 'ok'})

    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON: {e}")
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        logger.error(f"Error processing webhook: {e}", exc_info=True)
        return JsonResponse({'error': 'Internal error'}, status=500)


def set_webhook(request):
    """
    Helper view to set the webhook URL on Telegram
    """
    import requests

    bot_token = settings.TELEGRAM_BOT_TOKEN
    webhook_url = settings.TELEGRAM_WEBHOOK_URL

    if not bot_token:
        return JsonResponse({
            'error': 'TELEGRAM_BOT_TOKEN not set in environment'
        }, status=400)

    url = f"https://api.telegram.org/bot{bot_token}/setWebhook"
    response = requests.post(url, json={'url': webhook_url})

    return JsonResponse(response.json())


def bot_info(request):
    """
    Get information about the bot
    """
    import requests

    bot_token = settings.TELEGRAM_BOT_TOKEN

    if not bot_token:
        return JsonResponse({
            'error': 'TELEGRAM_BOT_TOKEN not set'
        }, status=400)

    url = f"https://api.telegram.org/bot{bot_token}/getMe"
    response = requests.get(url)

    return JsonResponse(response.json())
