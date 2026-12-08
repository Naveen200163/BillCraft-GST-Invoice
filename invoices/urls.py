from django.urls import path
from . import views

urlpatterns = [
    # Authentication
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    # Dashboard & Masters
    path("", views.dashboard, name="dashboard"),
    path("settings/", views.business_settings, name="business_settings"),
    path("customers/", views.customer_list, name="customer_list"),
    path("products/", views.product_list, name="product_list"),

    # Invoices & Business Ops
    path("invoice/create/", views.create_invoice, name="create_invoice"),
    path("invoice/<int:pk>/", views.invoice_detail, name="invoice_detail"),
    path("invoice/<int:pk>/paid/", views.mark_invoice_paid, name="mark_invoice_paid"),
    path("invoice/<int:pk>/cancel/", views.cancel_invoice, name="cancel_invoice"),
    path("invoice/<int:pk>/pdf/", views.download_invoice_pdf, name="download_invoice_pdf"),
    path("export/gstr1/", views.export_gstr1_csv, name="export_gstr1_csv"),

    # JSON Auto-fill & DRF API
    path("api/customer/<int:pk>/", views.customer_detail_json, name="customer_detail_json"),
    path("api/product/<int:pk>/", views.product_detail_json, name="product_detail_json"),
    path("api/invoices/", views.InvoiceListCreateAPIView.as_view(), name="api_invoice_list"),
]