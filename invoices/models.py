from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.dateparse import parse_date

from .validators import GST_STATE_CODES, classify_hsn_sac, validate_gstin

STATE_CHOICES = [(code, f"{code} - {name}") for code, name in GST_STATE_CODES.items()]


class BusinessProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    company_name = models.CharField(max_length=150)
    gstin = models.CharField(max_length=15, validators=[validate_gstin])
    address = models.TextField()
    state_code = models.CharField(max_length=2, choices=STATE_CHOICES, default="33")
    phone = models.CharField(max_length=15)
    upi_id = models.CharField(max_length=100, blank=True)
    bank_details = models.TextField(blank=True)
    signature = models.ImageField(upload_to="signatures/", blank=True, null=True)

    def clean(self):
        if self.gstin:
            self.gstin = self.gstin.strip().upper()
            if self.gstin[:2] != self.state_code:
                raise ValidationError("Supplier GSTIN first 2 digits-um selected State Code-um match aagala.")

    def __str__(self):
        return self.company_name


class Customer(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=150)
    gstin = models.CharField(max_length=15, blank=True, validators=[validate_gstin])
    phone = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)
    billing_address = models.TextField()
    state_code = models.CharField(max_length=2, choices=STATE_CHOICES, default="33")

    def save(self, *args, **kwargs):
        if self.gstin:
            self.gstin = self.gstin.strip().upper()
            if self.gstin[:2] in GST_STATE_CODES:
                self.state_code = self.gstin[:2]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Product(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=150)
    hsn_sac = models.CharField(max_length=8)
    code_type = models.CharField(max_length=3, default="HSN", editable=False)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("18.00"))
    stock_qty = models.PositiveIntegerField(default=0)

    def clean(self):
        self.code_type = classify_hsn_sac(self.hsn_sac)

    def save(self, *args, **kwargs):
        self.code_type = classify_hsn_sac(self.hsn_sac)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.hsn_sac})"


class Invoice(models.Model):
    STATUS_CHOICES = [
        ("PAID", "Paid"),
        ("UNPAID", "Unpaid"),
        ("OVERDUE", "Overdue"),
        ("CANCELLED", "Cancelled"),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT)
    invoice_number = models.CharField(max_length=50, blank=True)
    invoice_date = models.DateField(default=timezone.now)
    due_date = models.DateField(null=True, blank=True)
    place_of_supply = models.CharField(max_length=2, choices=STATE_CHOICES, default="33")
    payment_mode = models.CharField(max_length=30, default="UPI / Bank Transfer")
    reverse_charge = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="UNPAID")
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_tax = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    round_off = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "invoice_number"],
                name="unique_invoice_number_per_user",
            )
        ]

    @property
    def is_inter_state(self):
        seller_state = getattr(getattr(self.user, "businessprofile", None), "state_code", "33")
        return seller_state != self.place_of_supply

    def get_tax_slab_summary(self):
        slabs = defaultdict(lambda: {
            "taxable": Decimal("0.00"),
            "cgst": Decimal("0.00"),
            "sgst": Decimal("0.00"),
            "igst": Decimal("0.00"),
            "total_tax": Decimal("0.00"),
        })
        for item in self.items.all():
            rate = item.gst_rate
            slabs[rate]["taxable"] += item.taxable_value
            slabs[rate]["cgst"] += item.cgst_amount
            slabs[rate]["sgst"] += item.sgst_amount
            slabs[rate]["igst"] += item.igst_amount
            slabs[rate]["total_tax"] += (item.cgst_amount + item.sgst_amount + item.igst_amount)
        return dict(sorted(slabs.items()))

    def recalculate_totals(self):
        items = self.items.all()
        sub = sum((i.taxable_value for i in items), Decimal("0.00"))
        tax = sum((i.cgst_amount + i.sgst_amount + i.igst_amount for i in items), Decimal("0.00"))
        exact_total = sub + tax
        rounded = exact_total.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        self.subtotal = sub
        self.total_tax = tax
        self.round_off = rounded - exact_total
        self.grand_total = rounded
        self.save()

    def save(self, *args, **kwargs):
        if isinstance(self.invoice_date, str):
            self.invoice_date = parse_date(self.invoice_date) or timezone.now().date()
        if isinstance(self.due_date, str):
            self.due_date = parse_date(self.due_date) if self.due_date else None

        if not self.invoice_number:
            today = self.invoice_date or timezone.now().date()
            if isinstance(today, str):
                today = parse_date(today) or timezone.now().date()
            fy_start = today.year if today.month >= 4 else today.year - 1
            fy_tag = f"{fy_start % 100:02d}-{(fy_start + 1) % 100:02d}"
            prefix = f"INV/{fy_tag}/"

            existing_numbers = Invoice.objects.filter(
                user=self.user,
                invoice_number__startswith=prefix,
            ).values_list("invoice_number", flat=True)

            max_seq = 0
            for num in existing_numbers:
                try:
                    seq_part = int(num.split("/")[-1])
                    if seq_part > max_seq:
                        max_seq = seq_part
                except (ValueError, IndexError):
                    continue

            next_seq = max_seq + 1
            candidate = f"{prefix}{next_seq:04d}"
            while Invoice.objects.filter(user=self.user, invoice_number=candidate).exists():
                next_seq += 1
                candidate = f"{prefix}{next_seq:04d}"

            self.invoice_number = candidate

        super().save(*args, **kwargs)

    def __str__(self):
        return self.invoice_number


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.SET_NULL)
    description = models.CharField(max_length=200)
    hsn_sac = models.CharField(max_length=8)
    code_type = models.CharField(max_length=3, default="HSN")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("18.00"))
    taxable_value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cgst_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sgst_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    igst_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def save(self, *args, **kwargs):
        self.code_type = classify_hsn_sac(self.hsn_sac)
        qty = Decimal(str(self.quantity))
        price = Decimal(str(self.unit_price))
        disc = Decimal(str(self.discount_percent))
        rate = Decimal(str(self.gst_rate))

        gross = qty * price
        discount = (gross * disc / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        self.taxable_value = gross - discount

        if self.invoice.is_inter_state:
            self.igst_amount = (self.taxable_value * rate / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            self.cgst_amount = Decimal("0.00")
            self.sgst_amount = Decimal("0.00")
        else:
            half_rate = rate / Decimal("2")
            self.cgst_amount = (self.taxable_value * half_rate / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            self.sgst_amount = (self.taxable_value * half_rate / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            self.igst_amount = Decimal("0.00")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.description} ({self.invoice.invoice_number})"