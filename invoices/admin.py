from django.contrib import admin
from .models import BusinessProfile, Customer, Invoice, InvoiceItem, Product

@admin.register(BusinessProfile)
class BusinessProfileAdmin(admin.ModelAdmin):
    list_display = ("company_name", "gstin", "state_code", "upi_id")

@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "gstin", "state_code", "phone")

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "code_type", "hsn_sac", "unit_price", "gst_rate", "stock_qty")

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "customer", "invoice_date", "status", "grand_total")
    list_filter = ("status", "place_of_supply")

admin.site.register(InvoiceItem)