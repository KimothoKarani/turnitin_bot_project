"""
Telegram Bot Message Handlers
Handles commands and messages from users
"""
import os
import logging
from datetime import date
from django.conf import settings
from django.utils import timezone
from asgiref.sync import sync_to_async
from telegram import Update
from telegram.ext import ContextTypes
from .models import TelegramUser, Document, UserUsage
from .tasks import process_document_submission  # ← IMPORT THIS

logger = logging.getLogger(__name__)

async def handle_start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles start command"""
    user = update.effective_user

    # Create or get user
    telegram_user, created = await sync_to_async(TelegramUser.objects.get_or_create)(
        telegram_id=user.id,
        defaults={
            'username': user.username,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'language_code': user.language_code
        }
    )

    welcome_message = (
        f"👋 Welcome {user.first_name}!\n\n"
        f"I'm your **Plagiarism Detection Bot**. Here's what I can do:\n\n"
        f"📤 **Submit Documents**\n"
        f"Send me PDF, DOCX, or TXT files to check for plagiarism\n\n"
        f"📊 **Get Reports**\n"
        f"Receive detailed similarity reports\n\n"
        f"**Commands:**\n"
        f"/start - Show this message\n"
        f"/check A3X9K2M7 - Check submission status\n"
        f"/history - View your submissions\n"
        f"/help - Get help\n\n"
        f"💡 **Tip:** Simply send me a document to get started!"
    )

    await update.message.reply_text(welcome_message, parse_mode='Markdown')
    logger.info(f"User {user.id} started the bot (Created: {created})")

async def handle_help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command"""
    help_text = (
        "**How to Use:**\n\n"
        "1️⃣ Send me a document (PDF, DOCX, TXT)\n"
        "2️⃣ I'll analyze it for plagiarism\n"
        "3️⃣ You'll get a report with similarity score\n\n"
        "**Supported Formats:**\n"
        "• PDF (.pdf)\n"
        "• Word (.docx, .doc)\n"
        "• Text (.txt)\n\n"
        "**Commands:**\n"
        "• /start - Get started\n"
        "• /check A3X9K2M7 - Check submission status\n"
        "• /history - View your submissions\n"
        "• /help - Show this message\n\n"
        "**Limits:**\n"
        "• Max file size: 20MB\n"
        "• Max submissions: 10 per day\n\n"
        "**Need Help?**\n"
        "Contact: support@bustboredom.com"
    )
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def handle_check_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /check <short_code> command"""
    user = update.effective_user

    if not context.args:
        await update.message.reply_text(
            "Usage: /check <code>\n\n"
            "Example: /check A3X9K2M7"
        )
        return

    try:
        short_code = context.args[0].upper()

        # Get user
        telegram_user = await sync_to_async(lambda: TelegramUser.objects.get(telegram_id=user.id))()

        # Get document by short_code
        document = await sync_to_async(lambda: Document.objects.get(short_code=short_code, user=telegram_user))()

        status_emoji = {
            'pending': '🔄',
            'processing': '⏳',
            'completed': '✅',
            'failed': '❌'
        }

        message = (
            f"{status_emoji.get(document.status, '❓')} **Status:** {document.status.title()}\n"
            f"📄 **File:** {document.file_name}\n"
            f"🔖 **Code:** {document.short_code}\n"
        )

        if document.status == 'completed':
            message += (
                f"\n📈 **Similarity Score:** {document.similarity_score}%\n"
                f"🔗 **Report:** {document.report_url or 'Processing...'}\n"
                f"✅ **Completed:** {document.completed_at.strftime('%Y-%m-%d %H:%M')}"
            )
        elif document.status == 'processing':
            message += "\n⏳ Analysis in progress... Please wait."
        elif document.status == 'failed':
            message += f"\n❌ **Error:** {document.error_message}"

        await update.message.reply_text(message, parse_mode='Markdown')

    except ValueError:
        await update.message.reply_text("❌ Invalid code format. Use format like: A3X9K2M7")
    except TelegramUser.DoesNotExist:
        await update.message.reply_text("❌ User not found. Please use /start first.")
    except Document.DoesNotExist:
        await update.message.reply_text("❌ Document not found or doesn't belong to you.")

async def handle_history_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /history command"""
    user = update.effective_user

    try:
        # Get or create user (in case they never used /start)
        telegram_user, created = await sync_to_async(TelegramUser.objects.get_or_create)(
            telegram_id=user.id,
            defaults={
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
            }
        )

        # Get documents list
        documents = await sync_to_async(lambda: list(
            Document.objects.filter(user=telegram_user).order_by('-created_at')[:10]
        ))()

        if not documents:
            await update.message.reply_text(
                "📭 No submissions yet.\n\n"
                "Send me a document to get started!"
            )
            return

        message = "📋 **Your Recent Submissions:**\n\n"

        for doc in documents:
            status_emoji = {
                'pending': '🔄',
                'processing': '⏳',
                'completed': '✅',
                'failed': '❌'
            }

            message += (
                f"{status_emoji[doc.status]} {doc.short_code} - {doc.file_name}\n"
                f"   Status: {doc.status.title()}"
            )

            if doc.similarity_score is not None:
                message += f" | Score: {doc.similarity_score}%"

            message += "\n\n"

        message += "\nUse /check <code> for detailed results.\nExample: /check A3X9K2M7"

        await update.message.reply_text(message, parse_mode='Markdown')

    except Exception as e:
        logger.error(f"Error in history command: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ An error occurred. Please try again or use /start first."
        )

async def handle_document_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle document uploads"""
    user = update.effective_user
    document = update.message.document

    try:
        # Get or create user
        telegram_user, _ = await sync_to_async(TelegramUser.objects.get_or_create)(
            telegram_id=user.id,
            defaults={
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
            }
        )

        # Check if user is blocked
        if telegram_user.is_blocked:
            await update.message.reply_text(
                "🚫 Your account has been blocked. Contact support for assistance."
            )
            return

        # Check daily limit
        today = date.today()
        usage, _ = await sync_to_async(UserUsage.objects.get_or_create)(
            user=telegram_user,
            date=today,
        )

        if usage.documents_submitted >= 10:
            await update.message.reply_text(
                "⚠️ You've reached your daily limit of 10 submissions.\n"
                "Please try again tomorrow or upgrade to premium."
            )
            return

        # Check file size (20MB limit)
        if document.file_size > 20 * 1024 * 1024:
            await update.message.reply_text(
                "❌ File too large! Maximum size is 20MB.\n"
                "Please compress or split your document."
            )
            return

        # Check file type
        allowed_extensions = ['.pdf', '.docx', '.doc', '.txt']
        file_ext = os.path.splitext(document.file_name)[1].lower()

        if file_ext not in allowed_extensions:
            await update.message.reply_text(
                f"❌ Unsupported file type: {file_ext}\n"
                f"Supported formats: PDF, DOCX, DOC, TXT"
            )
            return

        # Download file
        file = await context.bot.get_file(document.file_id)
        file_path = f"/tmp/{file.file_unique_id}_{document.file_name}"
        await file.download_to_drive(file_path)

        # Create document record
        doc = await sync_to_async(Document.objects.create)(
            user=telegram_user,
            file_name=document.file_name,
            file_size=document.file_size,
            file_path=file_path,
            telegram_file_id=document.file_id,
        )

        # Update usage
        usage.documents_submitted += 1
        await sync_to_async(usage.save)()

        # Send confirmation
        await update.message.reply_text(
            f"📄 Received: {document.file_name}\n"
            f"📊 Size: {document.file_size / 1024:.1f} KB\n\n"
            f"⏳ Processing... This may take a few minutes.\n"
            f"🔖 Submission Code: {doc.short_code}\n\n"
            f"Use /check {doc.short_code} to check status!"
        )

        # ✅ FIXED: Trigger Celery task
        await sync_to_async(process_document_submission.delay)(doc.id)

        logger.info(f"Document {doc.id} uploaded by user {user.id} and queued for processing")

    except Exception as e:
        logger.error(f"Error handling document upload: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ An error occurred while uploading your document. Please try again."
        )

async def handle_unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle unknown commands"""
    await update.message.reply_text(
        "Unknown command.\n\n"
        "Use /help to see available commands."
    )

async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle regular text messages"""
    await update.message.reply_text(
        "👋 Hi! Send me a document to check for plagiarism.\n\n"
        "Use /help to see what I can do!"
    )
