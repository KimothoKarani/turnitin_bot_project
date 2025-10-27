"""
Django Admin Configuration for Telegram Bot
"""
from django.contrib import admin
from django.utils.html import format_html
from .models import TelegramUser, Document, UserUsage


@admin.register(TelegramUser)
class TelegramUserAdmin(admin.ModelAdmin):
    list_display = [
        'telegram_id',
        'username',
        'first_name',
        'last_name',
        'document_count',
        'is_blocked',
        'created_at'
    ]
    list_filter = ['is_blocked', 'created_at', 'language_code']
    search_fields = ['username', 'first_name', 'last_name', 'telegram_id']
    readonly_fields = ['telegram_id', 'created_at', 'updated_at']
    date_hierarchy = 'created_at'

    def document_count(self, obj):
        """Display count of documents submitted"""
        count = obj.documents.count()
        return format_html(
            '<span style="color: {};">{}</span>',
            'green' if count > 0 else 'gray',
            count
        )

    document_count.short_description = 'Documents'

    actions = ['block_users', 'unblock_users']

    def block_users(self, request, queryset):
        """Block selected users"""
        updated = queryset.update(is_blocked=True)
        self.message_user(request, f'{updated} users blocked successfully.')

    block_users.short_description = 'Block selected users'

    def unblock_users(self, request, queryset):
        """Unblock selected users"""
        updated = queryset.update(is_blocked=False)
        self.message_user(request, f'{updated} users unblocked successfully.')

    unblock_users.short_description = 'Unblock selected users'


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = [
        'id',
        'user',
        'file_name',
        'status_badge',
        'similarity_score_display',
        'file_size_display',
        'created_at'
    ]
    list_filter = ['status', 'created_at']
    search_fields = ['file_name', 'user__username', 'user__first_name']
    readonly_fields = ['telegram_file_id', 'submission_id', 'created_at', 'submitted_at', 'completed_at']
    date_hierarchy = 'created_at'

    def status_badge(self, obj):
        """Display colored status badge"""
        colors = {
            'pending': '#FFA500',
            'processing': '#0000FF',
            'completed': '#008000',
            'failed': '#FF0000'
        }
        color = colors.get(obj.status, '#808080')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; '
            'border-radius: 3px; font-weight: bold;">{}</span>',
            color,
            obj.get_status_display().upper()
        )

    status_badge.short_description = 'Status'

    def similarity_score_display(self, obj):
        """Display similarity score with color coding"""
        if obj.similarity_score is None:
            return '-'

        if obj.similarity_score < 15:
            color = 'green'
        elif obj.similarity_score < 30:
            color = 'orange'
        else:
            color = 'red'

        return format_html(
            '<span style="color: {}; font-weight: bold;">{}%</span>',
            color,
            obj.similarity_score
        )

    similarity_score_display.short_description = 'Similarity'

    def file_size_display(self, obj):
        """Display file size in human-readable format"""
        size_kb = obj.file_size / 1024
        if size_kb < 1024:
            return f"{size_kb:.1f} KB"
        else:
            return f"{size_kb / 1024:.1f} MB"

    file_size_display.short_description = 'Size'


@admin.register(UserUsage)
class UserUsageAdmin(admin.ModelAdmin):
    list_display = ['user', 'date', 'documents_submitted']
    list_filter = ['date']
    search_fields = ['user__username', 'user__first_name']
    readonly_fields = ['user', 'date']
    date_hierarchy = 'date'
