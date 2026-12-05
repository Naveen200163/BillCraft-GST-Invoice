from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.profile_settings, name="profile_settings"),
    path("clients/", views.clients_view, name="clients"),
    path("clients/<int:pk>/delete/", views.delete_client, name="delete_client"),
    path("invoices/new/", views.create_invoice, name="create_invoice"),
    path("invoices/<int:pk>/", views.invoice_detail, name="invoice_detail"),
    path("invoices/<int:pk>/status/", views.update_invoice_status, name="update_invoice_status"),
    path("invoices/<int:pk>/delete/", views.delete_invoice, name="delete_invoice"),
    path("invoices/<int:pk>/pdf/", views.download_invoice_pdf, name="download_invoice_pdf"),
]