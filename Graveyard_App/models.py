
import os
import uuid
from datetime import date

from django.core.validators import FileExtensionValidator
from django.db import models
from django.contrib.auth.models import AbstractUser


# =========================================================
# CUSTOM USER
# =========================================================

class CustomUser(AbstractUser):

    ROLE_CHOICES = [
        ('Admin', 'Admin'),
        ('Staff', 'Staff'),
        ('Customer', 'Customer'),
    ]

    role = models.CharField(
        max_length=10,
        choices=ROLE_CHOICES,
        default='Customer'
    )

    # Monthly Staff Salary
    monthly_salary = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    def __str__(self):
        return self.username


# =========================================================
# DECEASED PERSON
# =========================================================

class DeceasedPerson(models.Model):

    GENDER_CHOICES = [
        ('Male', 'Male'),
        ('Female', 'Female'),
        ('Other', 'Other'),
    ]

    full_name = models.CharField(max_length=150)

    birth_date = models.DateField(
        null=True,
        blank=True
    )

    death_date = models.DateField()

    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES,
        blank=True
    )

    address = models.TextField(blank=True)

    photo = models.ImageField(
        upload_to='deceased_photos/',
        null=True,
        blank=True
    )

    remarks = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.full_name


# =========================================================
# GRAVE
# =========================================================

class Grave(models.Model):

    STATUS_CHOICES = [
        ('Available', 'Available'),
        ('Occupied', 'Occupied'),
    ]

    grave_id = models.CharField(
        max_length=30,
        unique=True
    )

    section = models.CharField(max_length=50)

    row = models.CharField(max_length=20)

    column = models.CharField(max_length=20)

    price_per_year = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=100
    )

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='Available'
    )

    notes = models.TextField(blank=True)

    # QR Code Identification
    qr_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    qr_code = models.ImageField(
        upload_to='grave_qr_codes/',
        blank=True,
        null=True
    )

    def __str__(self):
        return f"{self.grave_id} - {self.section}"


# =========================================================
# BURIAL RECORD
# =========================================================

class BurialRecord(models.Model):

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Expired', 'Expired'),
        ('Renewed', 'Renewed'),
        ('Archived', 'Archived'),
    ]

    deceased_person = models.ForeignKey(
        DeceasedPerson,
        on_delete=models.PROTECT,
        related_name='burial_records'
    )

    grave = models.ForeignKey(
        Grave,
        on_delete=models.PROTECT,
        related_name='burial_records'
    )

    burial_date = models.DateField()

    period_years = models.PositiveIntegerField(default=1)

    end_date = models.DateField()

    fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='Active'
    )

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def total_paid(self):
        total = 0
        for payment in self.payments.all():
            total += payment.amount
        return total

    def balance(self):
        return self.fee - self.total_paid()

    def days_left(self):
        return (self.end_date - date.today()).days

    def __str__(self):
        return f"{self.deceased_person.full_name} - {self.grave.grave_id}"


# =========================================================
# BOOKING DOCUMENT
# =========================================================

BOOKING_DOCUMENT_EXTENSIONS = ['pdf', 'jpg', 'jpeg', 'png']


def booking_document_path(instance, filename):

    extension = os.path.splitext(filename)[1].lower()

    return f'booking_documents/{uuid.uuid4().hex}{extension}'


# =========================================================
# BOOKING / FUTURE GRAVE RESERVATION
# =========================================================

class Booking(models.Model):

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Cancelled', 'Cancelled'),
        ('Completed', 'Completed'),
    ]

    RESERVATION_TYPE_CHOICES = [
        ('Regular', 'Regular Booking'),
        ('Future', 'Future Reservation'),
    ]

    customer = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='bookings'
    )

    grave = models.ForeignKey(
        Grave,
        on_delete=models.PROTECT,
        related_name='bookings'
    )

    deceased_name = models.CharField(max_length=150)

    birth_date = models.DateField(
        null=True,
        blank=True
    )

    death_date = models.DateField()

    burial_date = models.DateField()

    period_years = models.PositiveIntegerField(default=1)

    phone = models.CharField(max_length=25)

    notes = models.TextField(blank=True)

    total_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    reservation_type = models.CharField(
        max_length=10,
        choices=RESERVATION_TYPE_CHOICES,
        default='Regular'
    )

    reservation_expiry = models.DateField(
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='Pending'
    )

    admin_note = models.TextField(blank=True)

    DOCUMENT_TYPE_CHOICES = [
        ('NID', 'National ID (NID)'),
        ('Birth Certificate', 'Birth Certificate'),
        ('Death Certificate', 'Death Certificate'),
        ('Medical Certificate', 'Hospital / Doctor Certificate'),
        ('Other', 'Other Document'),
    ]

    document_type = models.CharField(
        max_length=30,
        choices=DOCUMENT_TYPE_CHOICES,
        blank=True
    )

    document = models.FileField(
        upload_to=booking_document_path,
        validators=[
            FileExtensionValidator(BOOKING_DOCUMENT_EXTENSIONS)
        ],
        null=True,
        blank=True
    )

    extra_document = models.FileField(
        upload_to=booking_document_path,
        validators=[
            FileExtensionValidator(BOOKING_DOCUMENT_EXTENSIONS)
        ],
        null=True,
        blank=True
    )

    burial = models.ForeignKey(
        BurialRecord,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bookings'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Booking #{self.pk} - {self.deceased_name}"


# =========================================================
# RENEWAL
# =========================================================

class Renewal(models.Model):

    burial = models.ForeignKey(
        BurialRecord,
        on_delete=models.CASCADE,
        related_name='renewals'
    )

    years = models.PositiveIntegerField()

    old_end_date = models.DateField()

    new_end_date = models.DateField()

    fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Renewal of {self.burial} (+{self.years} years)"


# =========================================================
# PAYMENT
# =========================================================

class Payment(models.Model):

    METHOD_CHOICES = [
        ('Cash', 'Cash'),
        ('Bank Transfer', 'Bank Transfer'),
        ('Card', 'Card'),
    ]

    burial = models.ForeignKey(
        BurialRecord,
        on_delete=models.CASCADE,
        related_name='payments'
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    method = models.CharField(
        max_length=15,
        choices=METHOD_CHOICES,
        default='Cash'
    )

    paid_date = models.DateField(default=date.today)

    notes = models.CharField(
        max_length=200,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payment {self.amount} for {self.burial}"


# =========================================================
# GRAVE MAINTENANCE REQUEST
# =========================================================

class MaintenanceRequest(models.Model):

    CATEGORY_CHOICES = [
        ('Grass Cutting', 'Grass Cutting'),
        ('Grave Cleaning', 'Grave Cleaning'),
        ('Grave Repair', 'Grave Repair'),
        ('Painting', 'Painting'),
        ('Boundary Repair', 'Boundary Repair'),
        ('Other', 'Other'),
    ]

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('In Progress', 'In Progress'),
        ('Completed', 'Completed'),
        ('Rejected', 'Rejected'),
    ]

    customer = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='maintenance_requests'
    )

    grave = models.ForeignKey(
        Grave,
        on_delete=models.PROTECT,
        related_name='maintenance_requests'
    )

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES
    )

    description = models.TextField()

    image = models.ImageField(
        upload_to='maintenance_requests/',
        blank=True,
        null=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Pending'
    )

    admin_note = models.TextField(
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Maintenance #{self.pk} - {self.grave.grave_id}"


# =========================================================
# FAMILY GRAVE REQUEST
# =========================================================

class FamilyGraveRequest(models.Model):

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Cancelled', 'Cancelled'),
    ]

    customer = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='family_grave_requests'
    )

    family_name = models.CharField(
        max_length=150
    )

    requested_graves = models.PositiveIntegerField()

    requested_grave_selections = models.ManyToManyField(
        Grave,
        blank=True,
        related_name='family_grave_requests'
    )

    preferred_section = models.CharField(
        max_length=50,
        blank=True
    )

    contact_number = models.CharField(
        max_length=25
    )

    notes = models.TextField(
        blank=True
    )

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default='Pending'
    )

    admin_note = models.TextField(
        blank=True
    )

    reviewed_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_family_requests'
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return f"{self.family_name} - {self.requested_graves} Graves"


# =========================================================
# FAMILY GRAVE GROUP
# =========================================================

class FamilyGraveGroup(models.Model):

    family_request = models.OneToOneField(
        FamilyGraveRequest,
        on_delete=models.PROTECT,
        related_name='family_group'
    )

    customer = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='family_grave_groups'
    )

    family_name = models.CharField(
        max_length=150
    )

    graves = models.ManyToManyField(
        Grave,
        related_name='family_groups'
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.family_name


# =========================================================
# STAFF TASK
# =========================================================

class StaffTask(models.Model):

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('In Progress', 'In Progress'),
        ('Completed', 'Completed'),
    ]

    PRIORITY_CHOICES = [
        ('Low', 'Low'),
        ('Medium', 'Medium'),
        ('High', 'High'),
        ('Urgent', 'Urgent'),
    ]

    title = models.CharField(
        max_length=200
    )

    description = models.TextField()

    assigned_to = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='assigned_tasks',
        limit_choices_to={'role': 'Staff'}
    )

    assigned_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_staff_tasks'
    )

    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default='Medium'
    )

    deadline = models.DateField(
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Pending'
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ['status', 'deadline', '-created_at']

    def __str__(self):
        return f"{self.title} - {self.assigned_to.username}"


# =========================================================
# STAFF SALARY PAYMENT
# =========================================================

class StaffSalaryPayment(models.Model):

    MONTH_CHOICES = [
        (1, 'January'),
        (2, 'February'),
        (3, 'March'),
        (4, 'April'),
        (5, 'May'),
        (6, 'June'),
        (7, 'July'),
        (8, 'August'),
        (9, 'September'),
        (10, 'October'),
        (11, 'November'),
        (12, 'December'),
    ]

    PAYMENT_STATUS_CHOICES = [
        ('Unpaid', 'Unpaid'),
        ('Paid', 'Paid'),
    ]

    PAYMENT_METHOD_CHOICES = [
        ('Cash', 'Cash'),
        ('Bank Transfer', 'Bank Transfer'),
        ('Mobile Banking', 'Mobile Banking'),
    ]

    staff = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='salary_payments',
        limit_choices_to={'role': 'Staff'}
    )

    month = models.PositiveSmallIntegerField(
        choices=MONTH_CHOICES
    )

    year = models.PositiveIntegerField()

    salary_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    status = models.CharField(
        max_length=10,
        choices=PAYMENT_STATUS_CHOICES,
        default='Unpaid'
    )

    paid_date = models.DateField(
        null=True,
        blank=True
    )

    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_CHOICES,
        blank=True
    )

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-year', '-month']
        constraints = [
            models.UniqueConstraint(
                fields=['staff', 'month', 'year'],
                name='unique_staff_monthly_salary'
            )
        ]

    def __str__(self):
        return (
            f"{self.staff.username} - "
            f"{self.get_month_display()} {self.year}"
        )
