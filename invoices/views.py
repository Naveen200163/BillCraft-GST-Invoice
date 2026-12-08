import csv
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST
from rest_framework import generics, permissions, serializers

from .models import BusinessProfile, Customer, Invoice, InvoiceItem, Product
from .pdf_utils import generate_invoice_pdf
from .validators import GST_STATE_CODES


# ==========================================
# 1. AUTHENTICATION VIEWS
# ==========================================

def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form_data = {"username": "", "email": ""}

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")

        form_data = {"username": username, "email": email}
        has_error = False

        if not username or not email or not password:
            messages.error(request, "Username, email address, and password are required.")
            has_error = True

        if email:
            try:
                validate_email(email)
            except ValidationError:
                messages.error(request, "Please enter a valid email address.")
                has_error = True

        if len(password) < 6:
            messages.error(request, "Password must be at least 6 characters long.")
            has_error = True
        elif password != confirm_password:
            messages.error(request, "Passwords do not match. Please re-enter and try again.")
            has_error = True

        if username and User.objects.filter(username__iexact=username).exists():
            messages.error(request, "This username is already taken. Please choose another.")
            has_error = True

        if email and User.objects.filter(email__iexact=email).exists():
            messages.error(request, "An account with this email address already exists.")
            has_error = True

        if not has_error:
            user = User.objects.create_user(username=username, email=email, password=password)
            login(request, user)
            messages.success(request, "Account created successfully! Please configure your GST profile.")
            return redirect("business_settings")

    return render(request, "register.html", {"form_data": form_data})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    entered_username = ""
    if request.method == "POST":
        entered_username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=entered_username, password=password)
        if user is not None:
            login(request, user)
            return redirect("dashboard")
        messages.error(request, "Invalid username or password.")

    return render(request, "login.html", {"entered_username": entered_username})


@login_required
def logout_view(request):
    logout(request)
    return redirect("login")


# ==========================================
# 2. DASHBOARD & BUSINESS SETTINGS
# ==========================================

@login_required
def dashboard(request):
    today = timezone.now().date()
    Invoice.objects.filter(
        user=request.user, status="UNPAID", due_date__lt=today
    ).update(status="OVERDUE")

    invoices = Invoice.objects.filter(user=request.user).select_related("customer").order_by("-invoice_date", "-id")

    query = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "").strip()

    if query:
        invoices = invoices.filter(
            Q(invoice_number__icontains=query) | Q(customer__name__icontains=query)
        )
    if status_filter:
        invoices = invoices.filter(status=status_filter)

    user_invoices = Invoice.objects.filter(user=request.user)
    total_revenue = user_invoices.filter(status="PAID").aggregate(total=Sum("grand_total"))["total"] or Decimal("0.00")
    pending_amount = user_invoices.filter(status__in=["UNPAID", "OVERDUE"]).aggregate(total=Sum("grand_total"))["total"] or Decimal("0.00")
    overdue_count = user_invoices.filter(status="OVERDUE").count()
    low_stock_products = Product.objects.filter(user=request.user, stock_qty__lte=5)
    profile = getattr(request.user, "businessprofile", None)

    context = {
        "invoices": invoices,
        "total_revenue": total_revenue,
        "pending_amount": pending_amount,
        "overdue_count": overdue_count,
        "low_stock_products": low_stock_products,
        "profile": profile,
        "query": query,
        "status_filter": status_filter,
        "current_month": today.strftime("%Y-%m"),
    }
    return render(request, "dashboard.html", context)


@login_required
def business_settings(request):
    profile, _ = BusinessProfile.objects.get_or_create(
        user=request.user,
        defaults={
            "company_name": request.user.username,
            "gstin": "",
            "address": "",
            "state_code": "33",
            "phone": "",
        },
    )

    if request.method == "POST":
        profile.company_name = request.POST.get("company_name", "").strip()
        profile.gstin = request.POST.get("gstin", "").strip().upper()
        profile.address = request.POST.get("address", "").strip()
        profile.state_code = request.POST.get("state_code", "33").strip()
        profile.phone = request.POST.get("phone", "").strip()
        profile.upi_id = request.POST.get("upi_id", "").strip()
        profile.bank_details = request.POST.get("bank_details", "").strip()

        if request.FILES.get("signature"):
            profile.signature = request.FILES["signature"]

        try:
            profile.full_clean()
            profile.save()
            messages.success(request, "Business Profile & GST Settings saved successfully.")
            return redirect("dashboard")
        except ValidationError as exc:
            for field_errors in exc.message_dict.values():
                for err in field_errors:
                    messages.error(request, err)

    context = {
        "profile": profile,
        "state_codes": GST_STATE_CODES,
    }
    return render(request, "business_settings.html", context)


# ==========================================
# 3. CUSTOMER & PRODUCT MASTER VIEWS
# ==========================================

@login_required
def customer_list(request):
    if request.method == "POST":
        customer = Customer(
            user=request.user,
            name=request.POST.get("name", "").strip(),
            gstin=request.POST.get("gstin", "").strip().upper(),
            phone=request.POST.get("phone", "").strip(),
            email=request.POST.get("email", "").strip(),
            billing_address=request.POST.get("billing_address", "").strip(),
            state_code=request.POST.get("state_code", "33").strip(),
        )
        if customer.gstin and customer.gstin[:2] in GST_STATE_CODES:
            customer.state_code = customer.gstin[:2]

        try:
            customer.full_clean()
            customer.save()
            messages.success(request, f"Customer '{customer.name}' added successfully.")
            return redirect("customer_list")
        except ValidationError as exc:
            for field_errors in exc.message_dict.values():
                for err in field_errors:
                    messages.error(request, err)

    customers = Customer.objects.filter(user=request.user).order_by("name")
    return render(request, "customers.html", {"customers": customers, "state_codes": GST_STATE_CODES})


@login_required
def product_list(request):
    if request.method == "POST":
        try:
            product = Product(
                user=request.user,
                name=request.POST.get("name", "").strip(),
                hsn_sac=request.POST.get("hsn_sac", "").strip(),
                unit_price=Decimal(request.POST.get("unit_price", "0") or "0"),
                gst_rate=Decimal(request.POST.get("gst_rate", "18") or "18"),
                stock_qty=int(request.POST.get("stock_qty", "0") or "0"),
            )
            product.full_clean()
            product.save()
            messages.success(request, f"Product '{product.name}' ({product.code_type}) added successfully.")
            return redirect("product_list")
        except (ValidationError, InvalidOperation, ValueError) as exc:
            if hasattr(exc, "message_dict"):
                for field_errors in exc.message_dict.values():
                    for err in field_errors:
                        messages.error(request, err)
            else:
                messages.error(request, str(exc))

    products = Product.objects.filter(user=request.user).order_by("name")
    return render(request, "products.html", {"products": products})


# ==========================================
# 4. INVOICE CREATION, DETAIL & OPS VIEWS
# ==========================================

@login_required
def create_invoice(request):
    customers = Customer.objects.filter(user=request.user).order_by("name")
    products = Product.objects.filter(user=request.user).order_by("name")
    profile = getattr(request.user, "businessprofile", None)

    if request.method == "POST":
        customer_id = request.POST.get("customer")
        if not customer_id:
            messages.error(request, "Please select a customer before generating the invoice.")
            return redirect("create_invoice")

        customer = get_object_or_404(Customer, pk=customer_id, user=request.user)
        raw_inv_date = request.POST.get("invoice_date", "").strip()
        raw_due_date = request.POST.get("due_date", "").strip()
        invoice_date = parse_date(raw_inv_date) or timezone.now().date()
        due_date = parse_date(raw_due_date) if raw_due_date else None
        place_of_supply = request.POST.get("place_of_supply") or customer.state_code
        payment_mode = request.POST.get("payment_mode", "UPI / Bank Transfer").strip()
        reverse_charge = request.POST.get("reverse_charge") == "on"
        status = request.POST.get("status", "UNPAID")

        descriptions = request.POST.getlist("description[]")
        hsn_codes = request.POST.getlist("hsn_sac[]")
        quantities = request.POST.getlist("quantity[]")
        prices = request.POST.getlist("unit_price[]")
        discounts = request.POST.getlist("discount_percent[]")
        gst_rates = request.POST.getlist("gst_rate[]")
        product_ids = request.POST.getlist("product_id[]")

        try:
            with transaction.atomic():
                invoice = Invoice.objects.create(
                    user=request.user,
                    customer=customer,
                    invoice_date=invoice_date,
                    due_date=due_date,
                    place_of_supply=place_of_supply,
                    payment_mode=payment_mode,
                    reverse_charge=reverse_charge,
                    status=status,
                )

                valid_items = 0
                for idx in range(len(descriptions)):
                    desc = descriptions[idx].strip()
                    if not desc:
                        continue

                    hsn = hsn_codes[idx].strip() if idx < len(hsn_codes) else ""
                    qty = Decimal(quantities[idx] or "1")
                    price = Decimal(prices[idx] or "0")
                    disc = Decimal(discounts[idx] or "0") if idx < len(discounts) else Decimal("0")
                    rate = Decimal(gst_rates[idx] or "18") if idx < len(gst_rates) else Decimal("18")

                    linked_product = None
                    if idx < len(product_ids) and product_ids[idx]:
                        linked_product = Product.objects.filter(pk=product_ids[idx], user=request.user).first()

                    item = InvoiceItem(
                        invoice=invoice,
                        product=linked_product,
                        description=desc,
                        hsn_sac=hsn,
                        quantity=qty,
                        unit_price=price,
                        discount_percent=disc,
                        gst_rate=rate,
                    )
                    item.save()
                    valid_items += 1

                    if linked_product and linked_product.stock_qty > 0:
                        linked_product.stock_qty = max(0, linked_product.stock_qty - int(qty))
                        linked_product.save(update_fields=["stock_qty"])

                if valid_items == 0:
                    raise ValidationError("Please add at least one line item to the invoice.")

                invoice.recalculate_totals()
                messages.success(request, f"Tax Invoice {invoice.invoice_number} generated successfully.")
                return redirect("invoice_detail", pk=invoice.pk)

        except (ValidationError, InvalidOperation, ValueError) as exc:
            err_msg = exc.message if hasattr(exc, "message") else str(exc)
            messages.error(request, f"Invoice Error: {err_msg}")

    context = {
        "customers": customers,
        "products": products,
        "profile": profile,
        "state_codes": GST_STATE_CODES,
        "today": timezone.now().date().isoformat(),
    }
    return render(request, "create_invoice.html", context)


@login_required
def invoice_detail(request, pk):
    invoice = get_object_or_404(
        Invoice.objects.select_related("customer").prefetch_related("items"),
        pk=pk,
        user=request.user,
    )
    context = {
        "invoice": invoice,
        "slab_summary": invoice.get_tax_slab_summary(),
        "whatsapp_url": build_whatsapp_share_url(invoice),
        "profile": getattr(request.user, "businessprofile", None),
    }
    return render(request, "invoice_detail.html", context)


@login_required
@require_POST
def mark_invoice_paid(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk, user=request.user)
    if invoice.status != "CANCELLED":
        invoice.status = "PAID"
        invoice.save(update_fields=["status"])
        messages.success(request, f"Invoice {invoice.invoice_number} marked as Paid.")
    return redirect("invoice_detail", pk=invoice.pk)


@login_required
@require_POST
@transaction.atomic
def cancel_invoice(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk, user=request.user)
    if invoice.status != "CANCELLED":
        for item in invoice.items.select_related("product"):
            if item.product:
                item.product.stock_qty += int(item.quantity)
                item.product.save(update_fields=["stock_qty"])
        invoice.status = "CANCELLED"
        invoice.save(update_fields=["status"])
        messages.warning(request, f"Invoice {invoice.invoice_number} has been cancelled and stock restored.")
    return redirect("invoice_detail", pk=invoice.pk)


@login_required
def download_invoice_pdf(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk, user=request.user)
    pdf_buffer = generate_invoice_pdf(invoice)
    safe_filename = invoice.invoice_number.replace("/", "_")
    response = HttpResponse(pdf_buffer, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{safe_filename}.pdf"'
    return response


@login_required
def export_gstr1_csv(request):
    month = request.GET.get("month", "").strip()
    invoices = (
        Invoice.objects.filter(user=request.user)
        .exclude(status="CANCELLED")
        .select_related("customer")
        .order_by("invoice_date")
    )
    if month and "-" in month:
        year, mon = month.split("-")
        invoices = invoices.filter(invoice_date__year=int(year), invoice_date__month=int(mon))

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="GSTR1_{month or "ALL"}.csv"'
    writer = csv.writer(response)
    writer.writerow([
        "GSTIN/UIN of Recipient", "Receiver Name", "Invoice Number",
        "Invoice Date", "Invoice Value", "Place Of Supply",
        "Reverse Charge", "Taxable Value", "IGST Amount", "CGST Amount", "SGST Amount",
    ])

    for inv in invoices:
        slabs = inv.get_tax_slab_summary()
        tot_cgst = sum(s["cgst"] for s in slabs.values())
        tot_sgst = sum(s["sgst"] for s in slabs.values())
        tot_igst = sum(s["igst"] for s in slabs.values())
        pos_label = f"{inv.place_of_supply}-{GST_STATE_CODES.get(inv.place_of_supply, '')}"
        writer.writerow([
            inv.customer.gstin or "URP",
            inv.customer.name,
            inv.invoice_number,
            inv.invoice_date.strftime("%d-%b-%Y"),
            f"{inv.grand_total:.2f}",
            pos_label,
            "Y" if inv.reverse_charge else "N",
            f"{inv.subtotal:.2f}",
            f"{tot_igst:.2f}",
            f"{tot_cgst:.2f}",
            f"{tot_sgst:.2f}",
        ])
    return response


def build_whatsapp_share_url(invoice):
    phone = "".join(ch for ch in (invoice.customer.phone or "") if ch.isdigit())
    if len(phone) == 10:
        phone = "91" + phone
    profile = getattr(invoice.user, "businessprofile", None)
    upi_line = f"\nUPI ID: {profile.upi_id}" if (profile and profile.upi_id) else ""
    msg = (
        f"Hello {invoice.customer.name},\n"
        f"Tax Invoice *{invoice.invoice_number}* ({invoice.invoice_date.strftime('%d-%b-%Y')}) "
        f"for *Rs. {invoice.grand_total:,.2f}* is ready.\n"
        f"Status: {invoice.get_status_display()}{upi_line}"
    )
    return f"https://wa.me/{phone}?text={quote(msg)}"


# ==========================================
# 5. JSON AUTO-FILL & DRF REST API VIEWS
# ==========================================

@login_required
def customer_detail_json(request, pk):
    customer = get_object_or_404(Customer, pk=pk, user=request.user)
    return JsonResponse({
        "id": customer.id,
        "name": customer.name,
        "gstin": customer.gstin,
        "billing_address": customer.billing_address,
        "state_code": customer.state_code,
        "state_name": GST_STATE_CODES.get(customer.state_code, ""),
        "phone": customer.phone,
    })


@login_required
def product_detail_json(request, pk):
    product = get_object_or_404(Product, pk=pk, user=request.user)
    return JsonResponse({
        "id": product.id,
        "name": product.name,
        "hsn_sac": product.hsn_sac,
        "code_type": product.code_type,
        "unit_price": str(product.unit_price),
        "gst_rate": str(product.gst_rate),
        "stock_qty": product.stock_qty,
    })


class InvoiceSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id", "invoice_number", "customer", "customer_name",
            "invoice_date", "due_date", "place_of_supply",
            "status", "subtotal", "total_tax", "round_off", "grand_total",
        ]
        read_only_fields = ["invoice_number", "subtotal", "total_tax", "round_off", "grand_total"]


class InvoiceListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = InvoiceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Invoice.objects.filter(user=self.request.user).order_by("-id")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)