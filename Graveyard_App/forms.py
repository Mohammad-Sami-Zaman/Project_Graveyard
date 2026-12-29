
from datetime import date

from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import (
    CustomUser,
    DeceasedPerson,
    Grave,
    BurialRecord,
    Booking,
    Payment,
    MaintenanceRequest,
    FamilyGraveRequest,
    FamilyGraveGroup,
    StaffTask,
    StaffSalaryPayment,
)


# =========================================================
# HELPER FUNCTION
# =========================================================

def add_years(original_date, years):
    """Safely add years, including leap-year dates."""

    try:
        return original_date.replace(
            year=original_date.year + years
        )
    except ValueError:
        return original_date.replace(
            month=2,
            day=28,
            year=original_date.year + years
        )


# =========================================================
# USER REGISTRATION FORM
# =========================================================

class CustomUserRegistrationForm(UserCreationForm):

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter email address',
        })
    )

    username = forms.CharField(
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Choose a username',
        })
    )

    first_name = forms.CharField(
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter first name',
        })
    )

    last_name = forms.CharField(
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter last name',
        })
    )

    role = forms.ChoiceField(
        choices=[
            ('Customer', 'Customer'),
        ],
        initial='Customer',
        widget=forms.HiddenInput()
    )

    class Meta:
        model = CustomUser

        fields = [
            'username',
            'first_name',
            'last_name',
            'email',
            'role',
            'password1',
            'password2',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['role'].choices = [
            ('Customer', 'Customer'),
        ]

        self.fields['password1'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Create a password',
        })

        self.fields['password2'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Confirm your password',
        })

        self.fields['password1'].help_text = ''
        self.fields['password2'].help_text = ''

    def save(self, commit=True):
        user = super().save(commit=False)

        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']

        user.role = 'Customer'
        user.is_staff = False
        user.is_superuser = False

        if commit:
            user.save()

        return user


# =========================================================
# DECEASED PERSON FORM
# =========================================================

class DeceasedPersonForm(forms.ModelForm):

    class Meta:
        model = DeceasedPerson

        fields = [
            'full_name',
            'birth_date',
            'death_date',
            'gender',
            'address',
            'photo',
            'remarks',
        ]

        widgets = {
            'full_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter full name',
            }),

            'birth_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'death_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'gender': forms.Select(attrs={
                'class': 'form-select',
            }),

            'address': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter address',
            }),

            'photo': forms.ClearableFileInput(attrs={
                'class': 'form-control',
            }),

            'remarks': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Additional remarks (optional)',
            }),
        }

    def clean(self):
        cleaned_data = super().clean()

        birth_date = cleaned_data.get('birth_date')
        death_date = cleaned_data.get('death_date')

        if birth_date and death_date and birth_date > death_date:
            self.add_error(
                'birth_date',
                'Birth date cannot be later than death date.'
            )

        if death_date and death_date > date.today():
            self.add_error(
                'death_date',
                'Death date cannot be in the future.'
            )

        return cleaned_data


# =========================================================
# DECEASED PERSON + BURIAL CREATION FORM
# =========================================================

class DeceasedBurialForm(DeceasedPersonForm):

    grave = forms.ModelChoiceField(
        queryset=Grave.objects.none(),
        label='Select Grave',
        widget=forms.Select(attrs={
            'class': 'form-select',
        })
    )

    burial_date = forms.DateField(
        label='Burial Date',
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
        })
    )

    period_years = forms.IntegerField(
        min_value=1,
        initial=1,
        label='Maintenance Period (Years)',
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'min': 1,
        })
    )

    fee = forms.DecimalField(
        required=False,
        min_value=0,
        label='Burial Fee',
        help_text='Leave empty to calculate using the grave price per year.',
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'min': 0,
            'step': '0.01',
        })
    )

    burial_notes = forms.CharField(
        required=False,
        label='Burial Notes',
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Additional burial information (optional)',
        })
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['grave'].queryset = Grave.objects.filter(
            status='Available'
        ).order_by(
            'section',
            'grave_id'
        )

        self.fields['grave'].label_from_instance = lambda grave: (
            f'{grave.grave_id} - Section {grave.section} - '
            f'Row {grave.row} - Column {grave.column} - '
            f'{grave.price_per_year} per year'
        )

    def clean(self):
        cleaned_data = super().clean()

        death_date = cleaned_data.get('death_date')
        burial_date = cleaned_data.get('burial_date')
        period_years = cleaned_data.get('period_years')
        fee = cleaned_data.get('fee')

        if death_date and burial_date and burial_date < death_date:
            self.add_error(
                'burial_date',
                'Burial date cannot be before the date of death.'
            )

        if burial_date and burial_date > date.today():
            self.add_error(
                'burial_date',
                'Burial date cannot be in the future.'
            )

        if period_years is not None and period_years < 1:
            self.add_error(
                'period_years',
                'Maintenance period must be at least 1 year.'
            )

        if fee is not None and fee < 0:
            self.add_error(
                'fee',
                'Burial fee cannot be negative.'
            )

        return cleaned_data


# =========================================================
# GRAVE FORM
# =========================================================

class GraveForm(forms.ModelForm):

    class Meta:
        model = Grave

        fields = [
            'grave_id',
            'section',
            'row',
            'column',
            'price_per_year',
            'status',
            'notes',
        ]

        widgets = {
            'grave_id': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Example: GR-001',
            }),

            'section': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter section',
            }),

            'row': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter row',
            }),

            'column': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter column',
            }),

            'price_per_year': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 0,
                'step': '0.01',
            }),

            'status': forms.Select(attrs={
                'class': 'form-select',
            }),

            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Additional notes (optional)',
            }),
        }

    def clean_price_per_year(self):
        price = self.cleaned_data.get('price_per_year')

        if price is not None and price < 0:
            raise forms.ValidationError(
                'Price cannot be negative.'
            )

        return price


# =========================================================
# BURIAL RECORD FORM
# =========================================================

class BurialRecordForm(forms.ModelForm):

    class Meta:
        model = BurialRecord

        fields = [
            'deceased_person',
            'grave',
            'burial_date',
            'period_years',
            'end_date',
            'fee',
            'status',
            'notes',
        ]

        widgets = {
            'deceased_person': forms.Select(attrs={
                'class': 'form-select',
            }),

            'grave': forms.Select(attrs={
                'class': 'form-select',
            }),

            'burial_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'period_years': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1,
                'placeholder': 'Number of years',
            }),

            'end_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'fee': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 0,
                'step': '0.01',
            }),

            'status': forms.Select(attrs={
                'class': 'form-select',
            }),

            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Additional notes (optional)',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['fee'].required = False

    def clean(self):
        cleaned_data = super().clean()

        burial_date = cleaned_data.get('burial_date')
        end_date = cleaned_data.get('end_date')
        period_years = cleaned_data.get('period_years')
        grave = cleaned_data.get('grave')
        fee = cleaned_data.get('fee')

        if period_years is not None and period_years < 1:
            self.add_error(
                'period_years',
                'Burial period must be at least 1 year.'
            )

        if burial_date and end_date and end_date < burial_date:
            self.add_error(
                'end_date',
                'End date cannot be earlier than the burial date.'
            )

        if fee is not None and fee < 0:
            self.add_error(
                'fee',
                'Fee cannot be negative.'
            )

        if fee is None and grave and period_years and period_years >= 1:
            cleaned_data['fee'] = (
                grave.price_per_year * period_years
            )

        return cleaned_data


# =========================================================
# BOOKING / FUTURE GRAVE RESERVATION FORM
# =========================================================

class GravePriceSelect(forms.Select):

    def create_option(self, name, value, label, selected,
                      index, subindex=None, attrs=None):

        option = super().create_option(
            name, value, label, selected,
            index, subindex=subindex, attrs=attrs
        )

        grave_id = getattr(value, 'value', value)

        if grave_id:
            grave = Grave.objects.filter(
                pk=grave_id
            ).only('price_per_year').first()

            if grave:
                option['attrs']['data-price'] = str(
                    grave.price_per_year
                )

        return option


class BookingForm(forms.ModelForm):

    class Meta:
        model = Booking

        fields = [
            'grave',
            'reservation_type',
            'deceased_name',
            'birth_date',
            'death_date',
            'burial_date',
            'period_years',
            'phone',
            'notes',
            'document_type',
            'document',
            'extra_document',
        ]

        labels = {
            'grave': 'Select Grave',
            'reservation_type': 'Booking Type',
            'deceased_name': "Deceased person's full name",
            'birth_date': 'Date of birth',
            'death_date': 'Date of death',
            'burial_date': 'Preferred burial date',
            'period_years': 'Burial period (years)',
            'phone': 'Your phone number',
            'notes': 'Extra requests (optional)',
            'document_type': 'Document type',
            'document': 'Upload document (NID or certificate)',
            'extra_document': 'Another document (optional)',
        }

        help_texts = {
            'document': 'PDF, JPG or PNG, up to 5 MB. For example the NID, '
                        'birth certificate or death certificate of the deceased person.',
            'extra_document': 'PDF, JPG or PNG, up to 5 MB.',
        }

        widgets = {
            'grave': GravePriceSelect(attrs={
                'class': 'form-select',
            }),

            'reservation_type': forms.Select(attrs={
                'class': 'form-select',
            }),

            'deceased_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter full name',
            }),

            'birth_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'death_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'burial_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'period_years': forms.HiddenInput(),

            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter phone number',
            }),

            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Additional information (optional)',
            }),

            'document_type': forms.Select(attrs={
                'class': 'form-select',
            }),

            'document': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.jpg,.jpeg,.png',
            }),

            'extra_document': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.jpg,.jpeg,.png',
            }),
        }

    # Largest file a customer can upload (5 MB).
    MAX_DOCUMENT_SIZE = 5 * 1024 * 1024

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # A document about the deceased person is required.
        self.fields['document_type'].required = True
        self.fields['document'].required = True

        self.fields['document_type'].choices = [
            ('', 'Select document type'),
        ] + list(Booking.DOCUMENT_TYPE_CHOICES)

        self.fields['grave'].queryset = Grave.objects.filter(
            status='Available'
        ).exclude(
            burial_records__status__in=['Active', 'Renewed']
        ).exclude(
            bookings__status='Approved',
            bookings__burial__isnull=True
        ).distinct().order_by(
            'section',
            'grave_id'
        )

        self.fields['grave'].label_from_instance = lambda grave: (
            f'{grave.grave_id} - Section {grave.section} - '
            f'Row {grave.row} - Column {grave.column} - '
            f'{grave.price_per_year} per year'
        )

        self.fields['reservation_type'].choices = [
            ('Regular', 'Regular Booking'),
            ('Future', 'Future Grave Reservation'),
        ]

        self.fields['period_option'] = forms.ChoiceField(
            choices=[
                ('1', '1 Year'),
                ('5', '5 Years'),
                ('10', '10 Years'),
                ('custom', 'Custom Years'),
            ],
            initial='1',
            label='Select Burial Period',
            widget=forms.Select(attrs={
                'class': 'form-select',
                'id': 'id_period_option',
            })
        )

        self.fields['custom_years'] = forms.IntegerField(
            required=False,
            min_value=1,
            label='Enter Number of Years',
            widget=forms.NumberInput(attrs={
                'class': 'form-control',
                'id': 'id_custom_years',
                'min': 1,
                'placeholder': 'Enter years',
            })
        )

        self.fields['period_years'].required = False

    def clean(self):
        cleaned_data = super().clean()

        grave = cleaned_data.get('grave')
        reservation_type = cleaned_data.get('reservation_type')

        birth_date = cleaned_data.get('birth_date')
        death_date = cleaned_data.get('death_date')
        burial_date = cleaned_data.get('burial_date')

        period_option = cleaned_data.get('period_option')
        custom_years = cleaned_data.get('custom_years')

        today = date.today()

        if period_option == 'custom':

            if not custom_years:
                self.add_error(
                    'custom_years',
                    'Please enter the number of years.'
                )
                period_years = None

            else:
                period_years = custom_years

        elif period_option in ['1', '5', '10']:
            period_years = int(period_option)

        else:
            self.add_error(
                'period_option',
                'Please select a valid burial period.'
            )
            period_years = None

        cleaned_data['period_years'] = period_years

        if birth_date and death_date and birth_date > death_date:
            self.add_error(
                'birth_date',
                'Birth date cannot be later than death date.'
            )

        if death_date and death_date > today:
            self.add_error(
                'death_date',
                'Death date cannot be in the future.'
            )

        if burial_date and burial_date < today:
            self.add_error(
                'burial_date',
                'Burial date cannot be in the past.'
            )

        if death_date and burial_date and burial_date < death_date:
            self.add_error(
                'burial_date',
                'Burial date cannot be before the date of death.'
            )

        if reservation_type == 'Future':
            if burial_date and burial_date <= today:
                self.add_error(
                    'burial_date',
                    'Future reservation requires a future burial date.'
                )

        if grave and burial_date and period_years:

            requested_end_date = add_years(
                burial_date,
                period_years
            )

            existing_burials = BurialRecord.objects.filter(
                grave=grave,
                status__in=['Active', 'Renewed']
            )

            for burial in existing_burials:

                if (
                    burial.burial_date <= requested_end_date
                    and burial.end_date >= burial_date
                ):
                    self.add_error(
                        'grave',
                        'This grave is already occupied during '
                        'your selected burial period.'
                    )
                    break

            existing_bookings = Booking.objects.filter(
                grave=grave,
                status='Approved'
            )

            if self.instance.pk:
                existing_bookings = existing_bookings.exclude(
                    pk=self.instance.pk
                )

            for booking in existing_bookings:

                existing_end_date = add_years(
                    booking.burial_date,
                    booking.period_years
                )

                if (
                    booking.burial_date <= requested_end_date
                    and existing_end_date >= burial_date
                ):
                    self.add_error(
                        'grave',
                        'This grave already has an approved '
                        'reservation for an overlapping period.'
                    )
                    break

        return cleaned_data

    def _check_document_size(self, field_name):

        upload = self.cleaned_data.get(field_name)

        if upload and upload.size > self.MAX_DOCUMENT_SIZE:
            raise forms.ValidationError(
                'The file is too large. Please upload a file of 5 MB or less.'
            )

        return upload

    def clean_document(self):
        return self._check_document_size('document')

    def clean_extra_document(self):
        return self._check_document_size('extra_document')

    def save(self, commit=True):

        booking = super().save(commit=False)

        grave = self.cleaned_data.get('grave')
        period_years = self.cleaned_data.get('period_years')

        if grave and period_years:

            booking.period_years = period_years

            booking.total_fee = (
                grave.price_per_year * period_years
            )

        if commit:
            booking.save()

        return booking


# =========================================================
# RENEWAL FORM
# =========================================================

class RenewalForm(forms.Form):

    years = forms.IntegerField(
        min_value=1,
        initial=1,
        label='Extend by (years)',

        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'min': 1,
        })
    )

    fee = forms.DecimalField(
        required=False,
        min_value=0,
        label='Renewal fee',

        help_text='Leave empty to use: grave price x years.',

        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'step': '0.01',
            'min': 0,
        })
    )


# =========================================================
# PAYMENT FORM
# =========================================================

class PaymentForm(forms.ModelForm):

    class Meta:
        model = Payment

        fields = [
            'amount',
            'method',
            'paid_date',
            'notes',
        ]

        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': 0.01,
            }),

            'method': forms.Select(attrs={
                'class': 'form-select',
            }),

            'paid_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'notes': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Payment notes (optional)',
            }),
        }

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')

        if amount is not None and amount <= 0:
            raise forms.ValidationError(
                'Payment amount must be greater than zero.'
            )

        return amount


# =========================================================
# GRAVE MAINTENANCE REQUEST FORM
# =========================================================

class MaintenanceRequestForm(forms.ModelForm):

    class Meta:
        model = MaintenanceRequest

        fields = [
            'grave',
            'category',
            'description',
            'image',
        ]

        labels = {
            'grave': 'Select Grave',
            'category': 'Maintenance Category',
            'description': 'Problem Description',
            'image': 'Upload Problem Image',
        }

        widgets = {
            'grave': forms.Select(attrs={
                'class': 'form-select',
            }),

            'category': forms.Select(attrs={
                'class': 'form-select',
            }),

            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': (
                    'Describe the maintenance problem '
                    'in detail...'
                ),
            }),

            'image': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': 'image/*',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['grave'].queryset = Grave.objects.all().order_by(
            'section',
            'grave_id'
        )

        self.fields['grave'].label_from_instance = lambda grave: (
            f'{grave.grave_id} - Section {grave.section} - '
            f'Row {grave.row} - Column {grave.column}'
        )

        self.fields['image'].required = False

    def clean_description(self):
        description = self.cleaned_data.get('description')

        if description and len(description.strip()) < 10:
            raise forms.ValidationError(
                'Please provide at least 10 characters '
                'describing the maintenance problem.'
            )

        return description

    def clean_image(self):
        image = self.cleaned_data.get('image')

        if image:
            allowed_types = [
                'image/jpeg',
                'image/png',
                'image/webp',
            ]

            if image.content_type not in allowed_types:
                raise forms.ValidationError(
                    'Only JPG, PNG and WEBP images are allowed.'
                )

            if image.size > 5 * 1024 * 1024:
                raise forms.ValidationError(
                    'Image size cannot exceed 5 MB.'
                )

        return image


# =========================================================
# FAMILY GRAVE REQUEST FORM
# =========================================================

class FamilyGraveRequestForm(forms.ModelForm):

    class Meta:
        model = FamilyGraveRequest

        fields = [
            'family_name',
            'requested_graves',
            'contact_number',
            'notes',
        ]

        labels = {
            'family_name': 'Family Name',
            'requested_graves': 'Number of Graves Required',
            'contact_number': 'Contact Number',
            'notes': 'Additional Information',
        }

        widgets = {
            'family_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter family name',
            }),

            'requested_graves': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1,
                'placeholder': 'How many graves do you need?',
            }),

            'contact_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter your contact number',
            }),

            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': (
                    'Additional information or special requests '
                    '(optional)'
                ),
            }),
        }

    def clean_family_name(self):
        family_name = self.cleaned_data.get('family_name')

        if family_name:
            family_name = family_name.strip()

            if len(family_name) < 2:
                raise forms.ValidationError(
                    'Family name must contain at least 2 characters.'
                )

        return family_name

    def clean_requested_graves(self):
        requested_graves = self.cleaned_data.get('requested_graves')

        if requested_graves is not None and requested_graves < 1:
            raise forms.ValidationError(
                'You must request at least one grave.'
            )

        return requested_graves

    def clean_contact_number(self):
        contact_number = self.cleaned_data.get('contact_number')

        if contact_number:
            contact_number = contact_number.strip()

            if len(contact_number) < 7:
                raise forms.ValidationError(
                    'Please enter a valid contact number.'
                )

        return contact_number


# =========================================================
# FAMILY GRAVE APPROVAL FORM
# =========================================================

class FamilyGraveApprovalForm(forms.Form):

    graves = forms.ModelMultipleChoiceField(
        queryset=Grave.objects.none(),
        label='Selected Family Graves',
        required=True,
        widget=forms.SelectMultiple(attrs={
            'class': 'form-select',
            'size': 8,
        }),
        help_text=(
            "The customer's selected graves are preselected. "
            "You may change them if necessary. Select exactly "
            "the number of graves requested."
        )
    )

    admin_note = forms.CharField(
        required=False,
        label='Admin Note',
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Optional approval remarks...',
        })
    )

    def __init__(self, *args, **kwargs):

        self.family_request = kwargs.pop(
            'family_request',
            None
        )

        super().__init__(*args, **kwargs)

        available_graves = Grave.objects.filter(
            status='Available'
        ).exclude(
            burial_records__status__in=['Active', 'Renewed']
        ).exclude(
            bookings__status='Approved'
        ).exclude(
            family_groups__isnull=False
        ).distinct().order_by(
            'section',
            'row',
            'column',
            'grave_id'
        )

        self.fields['graves'].queryset = available_graves

        self.fields['graves'].label_from_instance = lambda grave: (
            f'{grave.grave_id} - Section {grave.section} - '
            f'Row {grave.row} - Column {grave.column}'
        )

        if self.family_request and not self.is_bound:

            requested_ids = (
                self.family_request.requested_grave_selections
                .filter(pk__in=available_graves.values('pk'))
                .values_list('pk', flat=True)
            )

            self.initial['graves'] = list(requested_ids)

    def clean_graves(self):

        selected_graves = self.cleaned_data.get('graves')

        if not self.family_request:
            raise forms.ValidationError(
                'Family request information is missing.'
            )

        if selected_graves is None:
            raise forms.ValidationError(
                'Please select the graves.'
            )

        requested_count = self.family_request.requested_graves
        selected_count = selected_graves.count()

        if selected_count != requested_count:
            raise forms.ValidationError(
                f'The customer requested {requested_count} graves. '
                f'Please select exactly {requested_count} graves.'
            )

        return selected_graves


# =========================================================
# STAFF ACCOUNT CREATION FORM
# =========================================================

class StaffCreationForm(UserCreationForm):

    first_name = forms.CharField(
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter first name',
        })
    )

    last_name = forms.CharField(
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter last name',
        })
    )

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter email address',
        })
    )

    username = forms.CharField(
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Choose a username',
        })
    )

    class Meta:
        model = CustomUser

        fields = [
            'username',
            'first_name',
            'last_name',
            'email',
            'password1',
            'password2',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['password1'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Create a password',
        })

        self.fields['password2'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Confirm password',
        })

        self.fields['password1'].help_text = ''
        self.fields['password2'].help_text = ''

    def save(self, commit=True):
        user = super().save(commit=False)

        user.role = 'Staff'
        user.is_staff = False
        user.is_superuser = False

        if commit:
            user.save()

        return user


# =========================================================
# STAFF ACCOUNT UPDATE FORM
# =========================================================

class StaffUpdateForm(forms.ModelForm):

    class Meta:
        model = CustomUser

        fields = [
            'username',
            'first_name',
            'last_name',
            'email',
            'is_active',
        ]

        labels = {
            'username': 'Username',
            'first_name': 'First Name',
            'last_name': 'Last Name',
            'email': 'Email Address',
            'is_active': 'Account Active',
        }

        widgets = {
            'username': forms.TextInput(attrs={
                'class': 'form-control',
            }),

            'first_name': forms.TextInput(attrs={
                'class': 'form-control',
            }),

            'last_name': forms.TextInput(attrs={
                'class': 'form-control',
            }),

            'email': forms.EmailInput(attrs={
                'class': 'form-control',
            }),

            'is_active': forms.CheckboxInput(attrs={
                'class': 'form-check-input',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['username'].required = True
        self.fields['first_name'].required = True
        self.fields['last_name'].required = True
        self.fields['email'].required = True


# =========================================================
# STAFF TASK ASSIGNMENT FORM
# =========================================================

class StaffTaskForm(forms.ModelForm):

    class Meta:
        model = StaffTask

        fields = [
            'title',
            'description',
            'assigned_to',
            'priority',
            'deadline',
        ]

        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter task title',
            }),

            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Describe the task',
            }),

            'assigned_to': forms.Select(attrs={
                'class': 'form-select',
            }),

            'priority': forms.Select(attrs={
                'class': 'form-select',
            }),

            'deadline': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['assigned_to'].queryset = CustomUser.objects.filter(
            role='Staff',
            is_active=True
        ).order_by('first_name', 'username')

# =========================================================
# STAFF MONTHLY SALARY FORM
# =========================================================

class StaffSalaryForm(forms.ModelForm):

    class Meta:
        model = CustomUser

        fields = [
            'monthly_salary',
        ]

        labels = {
            'monthly_salary': 'Monthly Salary (BDT)',
        }

        widgets = {
            'monthly_salary': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter monthly salary',
                'min': 0,
                'step': '0.01',
            }),
        }

    def clean_monthly_salary(self):

        salary = self.cleaned_data.get('monthly_salary')

        if salary is None or salary < 0:
            raise forms.ValidationError(
                'Monthly salary cannot be negative.'
            )

        return salary

# =========================================================
# STAFF SALARY PAYMENT FORM
# =========================================================

class StaffSalaryPaymentForm(forms.ModelForm):

    class Meta:
        model = StaffSalaryPayment

        fields = [
            'staff',
            'month',
            'year',
            'salary_amount',
            'status',
            'paid_date',
            'payment_method',
            'notes',
        ]

        labels = {
            'staff': 'Select Staff',
            'month': 'Salary Month',
            'year': 'Salary Year',
            'salary_amount': 'Salary Amount (BDT)',
            'status': 'Payment Status',
            'paid_date': 'Payment Date',
            'payment_method': 'Payment Method',
            'notes': 'Payment Notes',
        }

        widgets = {
            'staff': forms.Select(attrs={
                'class': 'form-select',
            }),

            'month': forms.Select(attrs={
                'class': 'form-select',
            }),

            'year': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter year',
                'min': 2000,
            }),

            'salary_amount': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter salary amount',
                'min': 0,
                'step': '0.01',
            }),

            'status': forms.Select(attrs={
                'class': 'form-select',
            }),

            'paid_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'payment_method': forms.Select(attrs={
                'class': 'form-select',
            }),

            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Additional payment notes (optional)',
            }),
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields['staff'].queryset = CustomUser.objects.filter(
            role='Staff',
            is_active=True
        ).order_by('first_name', 'username')

        self.fields['paid_date'].required = False
        self.fields['payment_method'].required = False

    def clean_salary_amount(self):

        amount = self.cleaned_data.get('salary_amount')

        if amount is None or amount < 0:
            raise forms.ValidationError(
                'Salary amount cannot be negative.'
            )

        return amount

    def clean_year(self):

        year = self.cleaned_data.get('year')

        if year is not None and year < 2000:
            raise forms.ValidationError(
                'Please enter a valid salary year.'
            )

        return year

    def clean(self):

        cleaned_data = super().clean()

        status = cleaned_data.get('status')
        paid_date = cleaned_data.get('paid_date')
        payment_method = cleaned_data.get('payment_method')

        if status == 'Paid':

            if not paid_date:
                self.add_error(
                    'paid_date',
                    'Please enter the payment date.'
                )

            if not payment_method:
                self.add_error(
                    'payment_method',
                    'Please select a payment method.'
                )

        return cleaned_data