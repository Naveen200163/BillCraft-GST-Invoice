from django.contrib import admin
from .models import BusinessProfile, Client, Invoice, InvoiceItem


class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 1


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'client', 'issue_date', 'due_date', 'status')
    list_filter = ('status', 'issue_date')
    inlines = [InvoiceItemInline]


admin.site.register(BusinessProfile)
admin.site.register(Client)