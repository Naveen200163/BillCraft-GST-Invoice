from datetime import date, timedelta
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from .models import (
    GST_RATES,
    INDIAN_STATES,
    STATUS_CHOICES,
    BusinessProfile,
    Client,
    Invoice,
    InvoiceItem,
)
from .pdf_utils import generate_invoice_pdf


def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")

        if not username or not password:
            messages.error(request, "Username and password are required.")
        elif password != confirm_password:
            messages.error(request, "Passwords do not match.")
        elif User.objects.filter(username=username).exists():
            messages.error(request, "Username is already taken.")
        else:
            user = User.objects.create_user(username=username, email=email, password=password)
            login(request, user)
            messages.success(request, "Account created! Set up your Business Profile to start invoicing.")
            return redirect("profile_settings")

    return render(request, "invoices/register.html")


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("dashboard")
        messages.error(request, "Invalid username or password.")

    return render(request, "invoices/login.html")


def logout_view(request):
    logout(request)
    return redirect("login")


@login_required
def dashboard(request):
    user_invoices = Invoice.objects.filter(user=request.user).select_related("client").prefetch_related("items")

    # KPI Calculations
    total_revenue = sum((inv.grand_total for inv in user_invoices if inv.status == "Paid"), Decimal("0.00"))
    pending_amount = sum((inv.grand_total for inv in user_invoices if inv.status != "Paid"), Decimal("0.00"))
    total_count = user_invoices.count()
    client_count = Client.objects.filter(user=request.user).count()

    # Filters
    status_filter = request.GET.get("status", "")
    search_query = request.GET.get("q", "").strip()

    filtered_invoices = user_invoices
    if status_filter:
        filtered_invoices = filtered_invoices.filter(status=status_filter)
    if search_query:
        filtered_invoices = filtered_invoices.filter(
            Q(invoice_number__icontains=search_query) | Q(client__name__icontains=search_query)
        )

    profile = BusinessProfile.objects.filter(user=request.user).first()

    context = {
        "invoices": filtered_invoices,
        "total_revenue": total_revenue,
        "pending_amount": pending_amount,
        "total_count": total_count,
        "client_count": client_count,
        "status_filter": status_filter,
        "search_query": search_query,
        "profile": profile,
    }
    return render(request, "invoices/dashboard.html", context)


@login_required
def profile_settings(request):
    profile = BusinessProfile.objects.filter(user=request.user).first()

    if request.method == "POST":
        business_name = request.POST.get("business_name", "").strip()
        gstin = request.POST.get("gstin", "").strip().upper()
        email = request.POST.get("email", "").strip()
        phone = request.POST.get("phone", "").strip()
        address = request.POST.get("address", "").strip()
        state = request.POST.get("state", "Tamil Nadu")

        if not business_name or not address:
            messages.error(request, "Business Name and Address are required.")
        else:
            if profile:
                profile.business_name = business_name
                profile.gstin = gstin
                profile.email = email
                profile.phone = phone
                profile.address = address
                profile.state = state
                profile.save()
            else:
                BusinessProfile.objects.create(
                    user=request.user,
                    business_name=business_name,
                    gstin=gstin,
                    email=email,
                    phone=phone,
                    address=address,
                    state=state,
                )
            messages.success(request, "Business profile saved successfully.")
            return redirect("dashboard")

    return render(request, "invoices/profile_settings.html", {
        "profile": profile,
        "states": [s[0] for s in INDIAN_STATES],
    })


@login_required
def clients_view(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        phone = request.POST.get("phone", "").strip()
        gstin = request.POST.get("gstin", "").strip().upper()
        address = request.POST.get("address", "").strip()
        state = request.POST.get("state", "Tamil Nadu")

        if not name:
            messages.error(request, "Client name is required.")
        else:
            Client.objects.create(
                user=request.user,
                name=name,
                email=email,
                phone=phone,
                gstin=gstin,
                address=address,
                state=state,
            )
            messages.success(request, f"Client '{name}' added.")
            return redirect("clients")

    clients = Client.objects.filter(user=request.user).order_by("-created_at")
    return render(request, "invoices/clients.html", {
        "clients": clients,
        "states": [s[0] for s in INDIAN_STATES],
    })


@login_required
def delete_client(request, pk):
    client = get_object_or_404(Client, pk=pk, user=request.user)
    if request.method == "POST":
        client.delete()
        messages.success(request, "Client deleted.")
    return redirect("clients")


@login_required
def create_invoice(request):
    clients = Client.objects.filter(user=request.user)
    if not clients.exists():
        messages.warning(request, "Add at least one client before creating an invoice.")
        return redirect("clients")

    next_num = f"INV-{date.today().year}-{Invoice.objects.filter(user=request.user).count() + 1:03d}"

    if request.method == "POST":
        client_id = request.POST.get("client")
        invoice_number = request.POST.get("invoice_number", next_num).strip()
        issue_date = request.POST.get("issue_date") or date.today()
        due_date = request.POST.get("due_date") or (date.today() + timedelta(days=15))
        status = request.POST.get("status", "Unpaid")
        notes = request.POST.get("notes", "").strip()

        descriptions = request.POST.getlist("description[]")
        hsn_codes = request.POST.getlist("hsn_code[]")
        quantities = request.POST.getlist("quantity[]")
        unit_prices = request.POST.getlist("unit_price[]")
        gst_rates = request.POST.getlist("gst_rate[]")

        valid_items = [
            (desc.strip(), hsn.strip(), qty, price, gst)
            for desc, hsn, qty, price, gst in zip(descriptions, hsn_codes, quantities, unit_prices, gst_rates)
            if desc.strip() and price
        ]

        if not valid_items:
            messages.error(request, "Please add at least one valid line item.")
        else:
            client = get_object_or_404(Client, pk=client_id, user=request.user)
            invoice = Invoice.objects.create(
                user=request.user,
                client=client,
                invoice_number=invoice_number,
                issue_date=issue_date,
                due_date=due_date,
                status=status,
                notes=notes,
            )

            for desc, hsn, qty, price, gst in valid_items:
                InvoiceItem.objects.create(
                    invoice=invoice,
                    description=desc,
                    hsn_code=hsn,
                    quantity=int(qty or 1),
                    unit_price=Decimal(price),
                    gst_rate=Decimal(gst or "18.00"),
                )

            messages.success(request, f"Invoice {invoice.invoice_number} created successfully!")
            return redirect("invoice_detail", pk=invoice.pk)

    profile = BusinessProfile.objects.filter(user=request.user).first()
    return render(request, "invoices/create_invoice.html", {
        "clients": clients,
        "next_num": next_num,
        "today": date.today().isoformat(),
        "default_due": (date.today() + timedelta(days=15)).isoformat(),
        "gst_rates": GST_RATES,
        "statuses": [s[0] for s in STATUS_CHOICES],
        "business_state": profile.state if profile else "Tamil Nadu",
    })


@login_required
def invoice_detail(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk, user=request.user)
    profile = BusinessProfile.objects.filter(user=request.user).first()
    return render(request, "invoices/invoice_detail.html", {
        "invoice": invoice,
        "profile": profile,
        "statuses": [s[0] for s in STATUS_CHOICES],
    })


@login_required
def update_invoice_status(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk, user=request.user)
    if request.method == "POST":
        new_status = request.POST.get("status")
        if new_status in dict(STATUS_CHOICES):
            invoice.status = new_status
            invoice.save()
            messages.success(request, f"Invoice {invoice.invoice_number} marked as {new_status}.")
    return redirect("invoice_detail", pk=invoice.pk)


@login_required
def delete_invoice(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk, user=request.user)
    if request.method == "POST":
        invoice.delete()
        messages.success(request, "Invoice deleted.")
    return redirect("dashboard")


@login_required
def download_invoice_pdf(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk, user=request.user)
    pdf_buffer = generate_invoice_pdf(invoice)
    response = HttpResponse(pdf_buffer, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{invoice.invoice_number}.pdf"'
    return response