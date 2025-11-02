"""
Celery Tasks for Background Document Processing
"""
import logging
import requests
from celery import shared_task
from django.utils import timezone
from django.conf import settings
from .models import Document

logger = logging.getLogger(__name__)

def send_telegram_message(chat_id, text):
    """Send message to Telegram user"""
    # ✅ FIXED: Use consistent variable name
    bot_token = getattr(settings, 'TELEGRAM_BOT_TOKEN', None) or getattr(settings, 'TELEGRAM_TOKEN', None)

    if not bot_token:
        logger.error("TELEGRAM_BOT_TOKEN or TELEGRAM_TOKEN not configured")
        return None

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "Markdown",
    }

    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        logger.info(f"Message sent to {chat_id}")
        return response.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to send message to {chat_id}: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error sending message: {e}")
        return None

@shared_task(bind=True, max_retries=3)
def process_document_submission(self, document_id):
    """
    Process document submission for plagiarism checking
    Runs asynchronously via Celery
    """
    try:
        # Convert string back to UUID
        from uuid import UUID
        if isinstance(document_id, str):
            document_id = UUID(document_id)

        document = Document.objects.get(id=document_id)
        document.mark_processing()

        logger.info(f"Processing document {document_id}: {document.file_name}")

        # TODO: Integrate with plagiarism API (Copyleaks/Turnitin)
        # For now, we'll simulate processing

        # Simulate API call (remove this when real API is integrated)
        import time
        import random

        time.sleep(5)  # Simulate processing time

        # Simulate result
        similarity_score = random.uniform(5.0, 45.0)
        report_url = f"https://example.com/report/{document_id}"

        # Update document with results
        document.mark_completed(similarity_score, report_url)

        # Notify user
        message_sent = send_telegram_message(
            document.user.telegram_id,
            f"✅ Analysis Complete!\n\n"
            f"📄 File: {document.file_name}\n"
            f"📈 Similarity Score: {similarity_score:.1f}%\n"
            f"🔗 Full Report: {report_url}\n\n"
            f"Use /history to see all your submissions."
        )

        if message_sent:
            logger.info(f"Document {document_id} processed successfully and user notified")
        else:
            logger.warning(f"Document {document_id} processed but notification failed")

    except Document.DoesNotExist:
        logger.error(f"Document {document_id} not found")

    except Exception as exc:
        logger.error(f"Error processing document {document_id}: {exc}", exc_info=True)

        # Retry with exponential backoff
        if self.request.retries < self.max_retries:
            retry_countdown = 60 * (2 ** self.request.retries)
            logger.info(f"Retrying document {document_id} in {retry_countdown} seconds (attempt {self.request.retries + 1}/{self.max_retries})")
            raise self.retry(exc=exc, countdown=retry_countdown)
        else:
            # Max retries reached, mark as failed
            try:
                document = Document.objects.get(id=document_id)
                document.mark_failed(f"Processing failed after {self.max_retries} retries: {exc}")

                send_telegram_message(
                    document.user.telegram_id,
                    f"❌ Analysis failed for '{document.file_name}'\n"
                    f"Please try again or contact support."
                )

                logger.error(f"Document {document_id} marked as failed after max retries")

            except Exception as e:
                logger.error(f"Failed to mark document {document_id} as failed: {e}")

@shared_task
def check_pending_submissions():
    """
    Periodic task to check for stuck submissions
    Runs every hour via Celery Beat
    """
    from datetime import timedelta

    # Find documents stuck in processing for > 30 minutes
    threshold = timezone.now() - timedelta(minutes=30)
    stuck_docs = Document.objects.filter(
        status='processing',
        submitted_at__lt=threshold
    )

    count = stuck_docs.count()

    if count > 0:
        logger.warning(f"Found {count} stuck documents, retrying...")

        for doc in stuck_docs:
            logger.warning(f"Document {doc.id} stuck in processing, retrying")
            process_document_submission.delay(doc.id)
    else:
        logger.info("No stuck documents found")

    return f"Checked and retried {count} stuck documents"
