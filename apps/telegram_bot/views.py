"""
Telegram Bot Views - Webhook Handler
"""
import json
import logging
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings

logger = logging.getLogger(__name__)


@csrf_exempt
@require_http_methods(["POST"])
def telegram_webhook(request):
    """
    Receive updates from Telegram via webhook
    """
    try:
        # Parse incoming update from Telegram
        data = json.loads(request.body.decode('utf-8'))
        logger.info(f"Received Telegram update: {data}")

        # TODO: Process the update (we'll add this next)
        # For now, just acknowledge receipt

        return JsonResponse({'status': 'ok'})

    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON received: {e}")
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        logger.error(f"Error processing webhook: {e}")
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
