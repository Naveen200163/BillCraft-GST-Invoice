from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

INDIAN_STATES = [
    ('Andhra Pradesh', 'Andhra Pradesh'),
    ('Delhi', 'Delhi'),
    ('Gujarat', 'Gujarat'),
    ('Karnataka', 'Karnataka'),
    ('Keralam', 'Keralam'),
    ('Madhya Pradesh', 'Madhya Pradesh'),
    ('Maharashtra', 'Maharashtra'),
    ('Punjab', 'Punjab'),
    ('Rajasthan', 'Rajasthan'),
    ('Tamil Nadu', 'Tamil Nadu'),
    ('Telangana', 'Telangana'),
    ('Uttar Pradesh', 'Uttar Pradesh'),
    ('West Bengal', 'West Bengal'),
    ('Other', 'Other'),
]

GST_RATES = [
    (Decimal('0.00'), '0% (Exempt)'),
    (Decimal('5.00'), '5%'),
    (Decimal('12.00'), '12%'),
    (Decimal('18.00'), '18%'),
    (Decimal('28.00'), '28%'),
]

STATUS_CHOICES = [
    ('Unpaid', 'Unpaid'),
    ('Paid', 'Paid'),
    ('Overdue', 'Overdue'),
]


class BusinessProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='business_profile')
    business_name = models.CharField(max_length=150)
    gstin = models.CharField(max_length=15, blank=True, help_text="15-digit GSTIN (optional)")
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=15, blank=True)
    address = models.TextField()
    state = models.CharField(max_length=50, choices=INDIAN_STATES, default='Tamil Nadu')

    def __str__(self):
        return self.business_name


class Client(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='clients')
    name = models.CharField(max_length=150)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=15, blank=True)
    gstin = models.CharField(max_length=15, blank=True)
    address = models.TextField(blank=True)
    state = models.CharField(max_length=50, choices=INDIAN_STATES, default='Tamil Nadu')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.state})"


class Invoice(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='invoices')
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='invoices')
    invoice_number = models.CharField(max_length=30)
    issue_date = models.DateField(default=timezone.now)
    due_date = models.DateField()
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='Unpaid')
    notes = models.TextField(blank=True, default="Thank you for your business!")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.invoice_number} - {self.client.name}"

    @property
    def is_interstate(self) -> bool:
        try:
            return self.user.business_profile.state != self.client.state
        except BusinessProfile.DoesNotExist:
            return False

    @property
    def subtotal(self) -> Decimal:
        return sum((item.base_amount for item in self.items.all()), Decimal('0.00'))

    @property
    def total_tax(self) -> Decimal:
        return sum((item.tax_amount for item in self.items.all()), Decimal('0.00'))

    @property
    def cgst_amount(self) -> Decimal:
        if self.is_interstate:
            return Decimal('0.00')
        return (self.total_tax / Decimal('2')).quantize(Decimal('0.01'))

    @property
    def sgst_amount(self) -> Decimal:
        if self.is_interstate:
            return Decimal('0.00')
        return (self.total_tax / Decimal('2')).quantize(Decimal('0.01'))

    @property
    def igst_amount(self) -> Decimal:
        if self.is_interstate:
            return self.total_tax.quantize(Decimal('0.01'))
        return Decimal('0.00')

    @property
    def grand_total(self) -> Decimal:
        return (self.subtotal + self.total_tax).quantize(Decimal('0.01'))


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items')
    description = models.CharField(max_length=255)
    hsn_code = models.CharField(max_length=15, blank=True, help_text="HSN/SAC Code")
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, choices=GST_RATES, default=Decimal('18.00'))

    def __str__(self):
        return f"{self.description} (x{self.quantity})"

    @property
    def base_amount(self) -> Decimal:
        return (Decimal(self.quantity) * self.unit_price).quantize(Decimal('0.01'))

    @property
    def tax_amount(self) -> Decimal:
        return ((self.base_amount * self.gst_rate) / Decimal('100')).quantize(Decimal('0.01'))

    @property
    def total_amount(self) -> Decimal:
        return (self.base_amount + self.tax_amount).quantize(Decimal('0.01'))