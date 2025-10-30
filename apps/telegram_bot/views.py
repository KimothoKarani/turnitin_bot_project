"""
Telegram Bot Views - Webhook Handler
"""
import json
import logging
import  asyncio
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

def get_application():
    """Get or create bot application"""
    global application
    if application is None:
        application = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()

        # Handlers
        application.add_handler(CommandHandler("start", handlers.handle_start_command))
        application.add_handler(CommandHandler("help", handlers.handle_help_command))
        application.add_handler(CommandHandler("check", handlers.handle_check_command))
        application.add_handler(CommandHandler("history", handlers.handle_history_command))
        application.add_handler(MessageHandler(filters.Document.ALL, handlers.handle_document_upload))
        application.add_handler(MessageHandler(filters.TEXT & ~ filters.COMMAND, handlers.handle_text_message))

        return application
    return None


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
            logger.error("TELEGRAN_BOT_TOKEN not configured")
            return JsonResponse({"error": "TELEGRAM_BOT_TOKEN not configured"}, status=500)

        # Create Update object
        update = Update.de_json(data, get_application().bot)

        # Process update asynchronously
        asyncio.run(get_application().process_update(update))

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
