
from datetime import date, timedelta
import re
from functools import wraps
from io import BytesIO

import qrcode

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.files.base import ContentFile
from django.db import transaction
from django.http import FileResponse, Http404
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.utils import timezone

from .models import (
    CustomUser,
    DeceasedPerson,
    Grave,
    BurialRecord,
    Booking,
    Renewal,
    Payment,
    MaintenanceRequest,
    FamilyGraveRequest,
    FamilyGraveGroup,
    StaffTask,
    StaffSalaryPayment,
)

from .forms import (
    CustomUserRegistrationForm,
    StaffCreationForm,
    DeceasedPersonForm,
    DeceasedBurialForm,
    GraveForm,
    BurialRecordForm,
    BookingForm,
    RenewalForm,
    PaymentForm,
    MaintenanceRequestForm,
    FamilyGraveRequestForm,
    FamilyGraveApprovalForm,
    StaffTaskForm,
    StaffSalaryForm,
    StaffSalaryPaymentForm,
    StaffUpdateForm,
)


# =========================================================
# ROLE AND PERMISSION HELPERS
# =========================================================

def role_dashboard(user):

    if user.role == 'Admin':
        return 'dashboard'

    elif user.role == 'Staff':
        return 'staff_dashboard'

    return 'customer_dashboard'


def admin_required(view_func):

    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):

        if request.user.role != 'Admin':

            messages.error(
                request,
                'You do not have permission to access that page.'
            )

            return redirect(role_dashboard(request.user))

        return view_func(request, *args, **kwargs)

    return wrapper


def staff_required(view_func):

    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):

        if request.user.role != 'Staff':

            messages.error(
                request,
                'You do not have permission to access that page.'
            )

            return redirect(role_dashboard(request.user))

        return view_func(request, *args, **kwargs)

    return wrapper


def customer_required(view_func):

    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):

        if request.user.role != 'Customer':

            messages.error(
                request,
                'You do not have permission to access that page.'
            )

            return redirect(role_dashboard(request.user))

        return view_func(request, *args, **kwargs)

    return wrapper



# =========================================================
# AUTHENTICATION
# =========================================================

def register_view(request):

    if request.user.is_authenticated:
        return redirect(role_dashboard(request.user))

    if request.method == 'POST':

        form = CustomUserRegistrationForm(request.POST)

        if form.is_valid():

            user = form.save(commit=False)

            user.role = 'Customer'
            user.is_staff = False
            user.is_superuser = False

            user.save()

            login(request, user)

            messages.success(
                request,
                'Your account has been created successfully.'
            )

            # Return to the service the visitor picked, if any.
            next_url = get_safe_next_url(request)

            if next_url:
                return redirect(next_url)

            return redirect('customer_dashboard')

    else:

        form = CustomUserRegistrationForm()

    return render(
        request,
        'Auth/register.html',
        {
            'form': form,
            'next': get_safe_next_url(request),
        }
    )


def get_safe_next_url(request):

    # The page the visitor wanted before being asked to log in.
    # Only links inside this website are accepted.

    next_url = (
        request.POST.get('next')
        or request.GET.get('next')
        or ''
    ).strip()

    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url

    return ''


def login_view(request):

    if request.user.is_authenticated:
        return redirect(role_dashboard(request.user))

    if request.method == 'POST':

        form = AuthenticationForm(
            request=request,
            data=request.POST
        )

        if form.is_valid():

            user = form.get_user()

            login(request, user)

            messages.success(
                request,
                f'Welcome back, {user.username}.'
            )

            # Return to the service the visitor picked, if any.
            next_url = get_safe_next_url(request)

            if next_url:
                return redirect(next_url)

            return redirect(role_dashboard(user))

    else:

        form = AuthenticationForm(request=request)

        # Tell the visitor why they were sent to the login page.
        if get_safe_next_url(request):

            messages.info(
                request,
                'Please log in or create an account to continue '
                'with the service you selected.'
            )

    return render(
        request,
        'Auth/login.html',
        {
            'form': form,
            'next': get_safe_next_url(request),
        }
    )


@login_required
@require_POST
def logout_view(request):

    logout(request)

    messages.success(
        request,
        'You have logged out successfully.'
    )

    return redirect('home')

# =========================================================
# STAFF ACCOUNT MANAGEMENT
# =========================================================

@admin_required
def staff_create(request):

    if request.method == 'POST':

        form = StaffCreationForm(request.POST)

        if form.is_valid():

            staff = form.save()

            messages.success(
                request,
                f'Staff account for {staff.get_full_name()} '
                'created successfully.'
            )

            return redirect('staff_create')

    else:

        form = StaffCreationForm()

    staff_members = CustomUser.objects.filter(
        role='Staff'
    ).order_by('first_name', 'username')

    context = {
        'form': form,
        'staff_members': staff_members,
        'title': 'Create Staff Account',
    }

    return render(
        request,
        'staff/staff_form.html',
        context
    )


# =========================================================
# COMMON HELPER FUNCTIONS
# =========================================================

def grave_number(grave):

    match = re.search(
        r'(\d+)$',
        grave.grave_id or ''
    )

    if match:
        return int(match.group(1))

    return 0


def add_years(start_date, years):

    try:

        return start_date.replace(
            year=start_date.year + years
        )

    except ValueError:

        return start_date.replace(
            year=start_date.year + years,
            month=2,
            day=28
        )


def get_active_burial(grave):

    return (
        BurialRecord.objects
        .filter(
            grave=grave,
            status='Active'
        )
        .select_related('deceased_person')
        .order_by('-created_at')
        .first()
    )


def sync_grave_status(grave):

    if not grave:
        return

    has_active_burial = BurialRecord.objects.filter(
        grave=grave,
        status='Active'
    ).exists()

    new_status = (
        'Occupied'
        if has_active_burial
        else 'Available'
    )

    if grave.status != new_status:

        grave.status = new_status

        grave.save(
            update_fields=['status']
        )


# =========================================================
# RESERVATION DATE HELPERS
# =========================================================

def get_booking_end_date(booking):

    return add_years(
        booking.burial_date,
        booking.period_years
    )


def check_grave_reservation_conflict(
    grave,
    burial_date,
    period_years,
    exclude_booking_id=None,
    exclude_burial_id=None
):

    requested_end_date = add_years(
        burial_date,
        period_years
    )

    # CHECK EXISTING BURIAL RECORDS

    existing_burials = BurialRecord.objects.filter(
        grave=grave,
        status__in=['Active', 'Renewed']
    )

    if exclude_burial_id:

        existing_burials = existing_burials.exclude(
            pk=exclude_burial_id
        )

    for burial in existing_burials:

        if (
            burial.burial_date <= requested_end_date
            and burial.end_date >= burial_date
        ):

            return (
                True,
                (
                    f'Grave {grave.grave_id} is occupied during '
                    'the selected period.'
                )
            )

    # CHECK APPROVED BOOKINGS / RESERVATIONS

    existing_bookings = Booking.objects.filter(
        grave=grave,
        status='Approved'
    )

    if exclude_booking_id:

        existing_bookings = existing_bookings.exclude(
            pk=exclude_booking_id
        )

    for booking in existing_bookings:

        existing_end_date = get_booking_end_date(booking)

        if (
            booking.burial_date <= requested_end_date
            and existing_end_date >= burial_date
        ):

            return (
                True,
                (
                    f'Grave {grave.grave_id} already has an '
                    'approved booking during the selected period.'
                )
            )

    return False, ''


# =========================================================
# GRAVE MAP HELPERS
# =========================================================


def build_grave_item(grave):

    burial = get_active_burial(grave)

    booking = (
        Booking.objects
        .filter(
            grave=grave,
            status='Approved'
        )
        .exclude(burial__isnull=False)
        .order_by('-created_at')
        .first()
    )

    if burial:
        map_status = 'Occupied'

    elif booking:
        map_status = 'Booked'

    else:
        map_status = 'Available'

    item = {
        'grave': grave,
        'burial': burial,
        'booking': booking,
        'map_status': map_status,
        'person_name': '',
        'birth_date': '',
        'death_date': '',
        'burial_date': '',
        'period_years': '',
        'end_date': '',
        'remaining_days': None,
    }

    if burial:

        person = burial.deceased_person

        item.update({
            'person_name': person.full_name,
            'birth_date': person.birth_date or '',
            'death_date': person.death_date or '',
            'burial_date': burial.burial_date,
            'period_years': burial.period_years,
            'end_date': burial.end_date,
            'remaining_days': (
                (burial.end_date - date.today()).days
                if burial.end_date
                else None
            ),
        })

    return item



def build_customer_sections(graves):

    sections = {}

    for grave in graves:

        item = build_grave_item(grave)

        section_name = (
            (grave.section or '').strip().upper()
            or 'Unassigned'
        )

        sections.setdefault(
            section_name,
            []
        ).append(item)

    section_list = []

    for section_name in sorted(sections):

        items = sorted(
            sections[section_name],
            key=lambda item: (
                grave_number(item['grave']),
                item['grave'].grave_id
            )
        )

        section_list.append({
            'grouper': section_name,
            'list': items,
        })

    return section_list


# =========================================================
# ADMIN DASHBOARD
# =========================================================

@admin_required
def dashboard_view(request):

    graves = list(
        Grave.objects.all().order_by(
            'section',
            'grave_id'
        )
    )

    grave_map = []

    for grave in graves:

        item = build_grave_item(grave)

        item['map_row'] = 1
        item['map_column'] = 1

        grave_map.append(item)

    section_positions = {}

    for item in grave_map:

        section_name = (
            (item['grave'].section or '').strip().upper()
            or 'Unassigned'
        )

        section_positions.setdefault(
            section_name,
            []
        ).append(item)

    for items in section_positions.values():

        items.sort(
            key=lambda item: (
                grave_number(item['grave']),
                item['grave'].grave_id
            )
        )

        for index, item in enumerate(items):

            item['map_row'] = (index // 3) + 1
            item['map_column'] = (index % 3) + 1

    total_graves = len(graves)

    available_graves = sum(
        1 for grave in graves
        if grave.status == 'Available'
    )

    occupied_graves = sum(
        1 for grave in graves
        if grave.status == 'Occupied'
    )

    today = date.today()

    context = {

        'grave_map': grave_map,

        'total_graves': total_graves,
        'available_graves': available_graves,
        'occupied_graves': occupied_graves,

        'total_deceased': DeceasedPerson.objects.count(),

        'total_burials': BurialRecord.objects.count(),

        'active_burials': BurialRecord.objects.filter(
            status='Active'
        ).count(),

        'pending_bookings': Booking.objects.filter(
            status='Pending'
        ).count(),

        'pending_reservations': Booking.objects.filter(
            reservation_type='Future',
            status='Pending'
        ).count(),

        'approved_reservations': Booking.objects.filter(
            reservation_type='Future',
            status='Approved'
        ).count(),

        'overdue_burials': BurialRecord.objects.filter(
            status='Active',
            end_date__lt=today
        ).count(),

        'ending_soon': BurialRecord.objects.filter(
            status='Active',
            end_date__gte=today,
            end_date__lte=today + timedelta(days=90)
        ).count(),
    }

    return render(
        request,
        'Project/dashboard.html',
        context
    )


# =========================================================
# CUSTOMER DASHBOARD
# =========================================================

@login_required
def customer_dashboard_view(request):

    if request.user.role == 'Admin':
        return redirect('dashboard')
    if request.user.role != 'Customer':
        return redirect(role_dashboard(request.user))

    context = {

        'total_graves': Grave.objects.count(),

        'available_graves': Grave.objects.filter(
            status='Available'
        ).count(),

        'occupied_graves': Grave.objects.filter(
            status='Occupied'
        ).count(),

        'pending_bookings': Booking.objects.filter(
            customer=request.user,
            status='Pending'
        ).count(),

        'approved_reservations': Booking.objects.filter(
            customer=request.user,
            reservation_type='Future',
            status='Approved'
        ).count(),
    }

    return render(
        request,
        'Project/customer_dashboard.html',
        context
    )


# =========================================================
# CUSTOMER GRAVEYARD MAP
# =========================================================


@login_required
def customer_graveyard_view(request):

    if request.user.role == 'Admin':
        return redirect('dashboard')
    if request.user.role != 'Customer':
        return redirect(role_dashboard(request.user))

    graves = list(
        Grave.objects.all().order_by(
            'section',
            'grave_id'
        )
    )

    section_list = build_customer_sections(graves)

    context = {

        'section_list': section_list,

        'grave_map': [
            item
            for section in section_list
            for item in section['list']
        ],

        'total_graves': len(graves),

        'available_graves': sum(
            1 for grave in graves
            if grave.status == 'Available'
        ),

        'occupied_graves': sum(
            1 for grave in graves
            if grave.status == 'Occupied'
        ),

        # Family grave selection
        'select_mode': request.GET.get('select_mode') == 'family',

        'required_count': request.GET.get('required_count', 0),
    }

    return render(
        request,
        'graves/customer_graveyard.html',
        context
    )


# =========================================================
# CUSTOMER GRAVE SEARCH
# =========================================================

@login_required
def customer_grave_search(request):

    if request.user.role == 'Admin':
        return redirect('dashboard')
    if request.user.role != 'Customer':
        return redirect(role_dashboard(request.user))

    query = request.GET.get('q', '').strip()

    results = []

    if query:

        graves = (
            Grave.objects
            .filter(
                Q(grave_id__icontains=query)
                | Q(section__icontains=query)
                | Q(
                    burial_records__deceased_person__full_name__icontains=query
                )
            )
            .distinct()
            .order_by('section', 'grave_id')
        )

        for grave in graves:

            results.append(
                build_grave_item(grave)
            )

    context = {
        'query': query,
        'results': results,
        'result_count': len(results),
    }

    return render(
        request,
        'graves/customer_grave_search.html',
        context
    )


# =========================================================
# DECEASED PERSON MANAGEMENT
# =========================================================

@admin_required
def deceased_list(request):

    deceased_people = DeceasedPerson.objects.all().order_by(
        'full_name'
    )

    query = request.GET.get('q', '').strip()

    if query:

        deceased_people = deceased_people.filter(
            Q(full_name__icontains=query)
            | Q(address__icontains=query)
        )

    return render(
        request,
        'deceased/deceased_list.html',
        {
            'deceased_people': deceased_people,
            'query': query,
        }
    )


@admin_required
def deceased_create(request):

    if request.method == 'POST':

        form = DeceasedBurialForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():

            person = form.save(commit=False)

            grave_id = form.cleaned_data['grave'].pk
            burial_date = form.cleaned_data['burial_date']
            period_years = form.cleaned_data['period_years']
            fee = form.cleaned_data['fee']
            burial_notes = form.cleaned_data['burial_notes']

            with transaction.atomic():

                grave = Grave.objects.select_for_update().get(
                    pk=grave_id
                )

                if grave.status != 'Available':

                    form.add_error(
                        'grave',
                        'This grave is no longer available. Please select another grave.'
                    )

                else:

                    conflict, error_message = check_grave_reservation_conflict(
                        grave=grave,
                        burial_date=burial_date,
                        period_years=period_years,
                    )

                    if conflict:

                        form.add_error('grave', error_message)

                    else:

                        person.save()

                        if fee is None:
                            fee = grave.price_per_year * period_years

                        BurialRecord.objects.create(
                            deceased_person=person,
                            grave=grave,
                            burial_date=burial_date,
                            period_years=period_years,
                            end_date=add_years(
                                burial_date,
                                period_years
                            ),
                            fee=fee,
                            status='Active',
                            notes=burial_notes,
                        )

                        sync_grave_status(grave)

                        messages.success(
                            request,
                            'Deceased person and burial record added successfully.'
                        )

                        return redirect('deceased_list')

    else:

        form = DeceasedBurialForm()

    return render(
        request,
        'deceased/deceased_form.html',
        {
            'form': form,
            'title': 'Add Deceased Person and Burial Record',
        }
    )



@admin_required
def deceased_update(request, pk):

    person = get_object_or_404(
        DeceasedPerson,
        pk=pk
    )

    if request.method == 'POST':

        form = DeceasedPersonForm(
            request.POST,
            request.FILES,
            instance=person
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                'Deceased person updated successfully.'
            )

            return redirect('deceased_list')

    else:

        form = DeceasedPersonForm(instance=person)

    return render(
        request,
        'deceased/deceased_form.html',
        {
            'form': form,
            'person': person,
            'title': 'Edit Deceased Person',
        }
    )


@admin_required
@require_POST
def deceased_delete(request, pk):

    person = get_object_or_404(
        DeceasedPerson,
        pk=pk
    )

    try:

        person.delete()

        messages.success(
            request,
            'Deceased person deleted successfully.'
        )

    except ProtectedError:

        messages.error(
            request,
            'This person has burial records and cannot be deleted.'
        )

    return redirect('deceased_list')


# =========================================================
# GRAVE MANAGEMENT
# =========================================================

@admin_required
def grave_list(request):

    graves = Grave.objects.all().order_by(
        'section',
        'grave_id'
    )

    query = request.GET.get('q', '').strip()

    if query:

        graves = graves.filter(
            Q(grave_id__icontains=query)
            | Q(section__icontains=query)
            | Q(status__icontains=query)
        )

    return render(
        request,
        'graves/grave_list.html',
        {
            'graves': graves,
            'query': query,
        }
    )


@admin_required
def grave_create(request):

    if request.method == 'POST':

        form = GraveForm(request.POST)

        if form.is_valid():

            grave = form.save(commit=False)

            grave.status = 'Available'
            grave.save()

            messages.success(
                request,
                'Grave added successfully.'
            )

            return redirect('grave_list')

    else:

        form = GraveForm()

    return render(
        request,
        'graves/grave_form.html',
        {
            'form': form,
            'title': 'Add Grave',
        }
    )


@admin_required
def grave_update(request, pk):

    grave = get_object_or_404(
        Grave,
        pk=pk
    )

    if request.method == 'POST':

        form = GraveForm(
            request.POST,
            instance=grave
        )

        if form.is_valid():

            updated_grave = form.save(commit=False)

            has_active_burial = BurialRecord.objects.filter(
                grave=grave,
                status='Active'
            ).exists()

            updated_grave.status = (
                'Occupied'
                if has_active_burial
                else 'Available'
            )

            updated_grave.save()

            messages.success(
                request,
                'Grave updated successfully.'
            )

            return redirect('grave_list')

    else:

        form = GraveForm(instance=grave)

    return render(
        request,
        'graves/grave_form.html',
        {
            'form': form,
            'grave': grave,
            'title': 'Edit Grave',
        }
    )


@admin_required
@require_POST
def grave_delete(request, pk):

    grave = get_object_or_404(
        Grave,
        pk=pk
    )

    try:

        grave.delete()

        messages.success(
            request,
            'Grave deleted successfully.'
        )

    except ProtectedError:

        messages.error(
            request,
            'This grave has related records and cannot be deleted.'
        )

    return redirect('grave_list')


# =========================================================
# GRAVE QR CODE IDENTIFICATION
# =========================================================

@admin_required
def generate_grave_qr(request, pk):

    grave = get_object_or_404(
        Grave,
        pk=pk
    )

    qr_url = request.build_absolute_uri(
        reverse(
            'public_grave_qr_detail',
            kwargs={'token': grave.qr_token}
        )
    )

    qr_image = qrcode.make(qr_url)

    image_buffer = BytesIO()

    qr_image.save(
        image_buffer,
        format='PNG'
    )

    if grave.qr_code:
        grave.qr_code.delete(save=False)

    file_name = f'{grave.grave_id}_qr.png'

    grave.qr_code.save(
        file_name,
        ContentFile(image_buffer.getvalue()),
        save=True
    )

    messages.success(
        request,
        f'QR Code generated successfully for Grave {grave.grave_id}.'
    )

    return render(
        request,
        'graves/grave_qr_print.html',
        {
            'grave': grave,
            'qr_url': qr_url,
        }
    )


def public_grave_qr_detail(request, token):

    grave = get_object_or_404(
        Grave.objects.prefetch_related(
            'burial_records__deceased_person'
        ),
        qr_token=token
    )

    burial = get_active_burial(grave)

    context = {

        'grave': grave,
        'burial': burial,

        'person_name': (
            burial.deceased_person.full_name
            if burial else ''
        ),

        'burial_date': (
            burial.burial_date
            if burial else None
        ),
    }

    return render(
        request,
        'graves/grave_qr_detail.html',
        context
    )


# =========================================================
# BURIAL RECORD MANAGEMENT
# =========================================================

@admin_required
def burial_list(request):

    burials = (
        BurialRecord.objects
        .select_related('deceased_person', 'grave')
        .all()
        .order_by('-burial_date')
    )

    query = request.GET.get('q', '').strip()

    selected_status = request.GET.get(
        'status',
        ''
    ).strip()

    if query:

        burials = burials.filter(
            Q(deceased_person__full_name__icontains=query)
            | Q(grave__grave_id__icontains=query)
        )

    allowed_statuses = [
        'Active',
        'Archived',
        'Expired',
        'Renewed',
    ]

    if selected_status in allowed_statuses:

        burials = burials.filter(
            status=selected_status
        )

    else:

        selected_status = ''

    return render(
        request,
        'burials/burial_list.html',
        {
            'burials': burials,
            'query': query,
            'selected_status': selected_status,
        }
    )


@admin_required
def burial_create(request):

    if request.method == 'POST':

        form = BurialRecordForm(request.POST)

        if form.is_valid():

            burial = form.save(commit=False)

            with transaction.atomic():

                grave = Grave.objects.select_for_update().get(
                    pk=burial.grave_id
                )

                if burial.status in ['Active', 'Renewed']:

                    conflict, error_message = (
                        check_grave_reservation_conflict(
                            grave=grave,
                            burial_date=burial.burial_date,
                            period_years=burial.period_years,
                        )
                    )

                    if conflict:

                        form.add_error(
                            'grave',
                            error_message
                        )

                        return render(
                            request,
                            'burials/burial_form.html',
                            {
                                'form': form,
                                'title': 'Add Burial Record',
                            }
                        )

                burial.save()

                sync_grave_status(grave)

            messages.success(
                request,
                'Burial record added successfully.'
            )

            return redirect('burial_list')

    else:

        form = BurialRecordForm()

    return render(
        request,
        'burials/burial_form.html',
        {
            'form': form,
            'title': 'Add Burial Record',
        }
    )


@admin_required
def burial_update(request, pk):

    burial = get_object_or_404(
        BurialRecord,
        pk=pk
    )

    old_grave = burial.grave

    if request.method == 'POST':

        form = BurialRecordForm(
            request.POST,
            instance=burial
        )

        if form.is_valid():

            updated_burial = form.save(commit=False)

            with transaction.atomic():

                grave = Grave.objects.select_for_update().get(
                    pk=updated_burial.grave_id
                )

                if updated_burial.status in ['Active', 'Renewed']:

                    conflict, error_message = (
                        check_grave_reservation_conflict(
                            grave=grave,
                            burial_date=updated_burial.burial_date,
                            period_years=updated_burial.period_years,
                            exclude_burial_id=burial.pk,
                        )
                    )

                    if conflict:

                        form.add_error(
                            'grave',
                            error_message
                        )

                        return render(
                            request,
                            'burials/burial_form.html',
                            {
                                'form': form,
                                'burial': burial,
                                'title': 'Edit Burial Record',
                            }
                        )

                updated_burial.save()

                sync_grave_status(old_grave)

                if updated_burial.grave_id != old_grave.pk:
                    sync_grave_status(grave)

            messages.success(
                request,
                'Burial record updated successfully.'
            )

            return redirect('burial_list')

    else:

        form = BurialRecordForm(instance=burial)

    return render(
        request,
        'burials/burial_form.html',
        {
            'form': form,
            'burial': burial,
            'title': 'Edit Burial Record',
        }
    )


@admin_required
@require_POST
def burial_delete(request, pk):

    with transaction.atomic():

        burial = get_object_or_404(
            BurialRecord.objects.select_for_update(),
            pk=pk
        )

        grave = burial.grave

        burial.delete()

        sync_grave_status(grave)

    messages.success(
        request,
        'Burial record deleted successfully.'
    )

    return redirect('burial_list')


# =========================================================
# BURIAL DETAIL
# =========================================================

@admin_required
def burial_detail(request, pk):

    burial = get_object_or_404(
        BurialRecord.objects.select_related(
            'deceased_person',
            'grave'
        ),
        pk=pk
    )

    return render(
        request,
        'burials/burial_detail.html',
        {
            'burial': burial,

            'renewals': burial.renewals.all().order_by(
                '-created_at'
            ),

            'payments': burial.payments.all().order_by(
                '-paid_date'
            ),
        }
    )


# =========================================================
# BURIAL RENEWAL
# =========================================================

@admin_required
def burial_renew(request, pk):

    burial = get_object_or_404(
        BurialRecord.objects.select_related(
            'grave',
            'deceased_person'
        ),
        pk=pk
    )

    if burial.status != 'Active':

        messages.error(
            request,
            'Only active burials can be renewed.'
        )

        return redirect(
            'burial_detail',
            pk=pk
        )

    if request.method == 'POST':

        form = RenewalForm(request.POST)

        if form.is_valid():

            years = form.cleaned_data['years']
            fee = form.cleaned_data['fee']

            if fee is None:
                fee = burial.grave.price_per_year * years

            with transaction.atomic():

                burial = BurialRecord.objects.select_for_update().get(
                    pk=pk
                )

                if burial.end_date >= date.today():
                    start_date = burial.end_date
                else:
                    start_date = date.today()

                new_end_date = add_years(
                    start_date,
                    years
                )

                Renewal.objects.create(
                    burial=burial,
                    years=years,
                    old_end_date=burial.end_date,
                    new_end_date=new_end_date,
                    fee=fee,
                )

                burial.end_date = new_end_date
                burial.period_years += years
                burial.fee += fee

                burial.save(
                    update_fields=[
                        'end_date',
                        'period_years',
                        'fee',
                    ]
                )

            messages.success(
                request,
                f'Burial renewed until {new_end_date:%d %b %Y}.'
            )

            return redirect(
                'burial_detail',
                pk=pk
            )

    else:

        form = RenewalForm()

    return render(
        request,
        'master/simple_form.html',
        {
            'form': form,
            'title': 'Renew Burial Period',

            'description': (
                f'{burial.deceased_person.full_name} - grave '
                f'{burial.grave.grave_id}. Current end date: '
                f'{burial.end_date:%d %b %Y}.'
            ),

            'button_text': 'Renew',
            'back_url': 'burial_detail',
            'back_pk': pk,
        }
    )


# =========================================================
# ARCHIVE BURIAL
# =========================================================

@admin_required
@require_POST
def burial_archive(request, pk):

    with transaction.atomic():

        burial = get_object_or_404(
            BurialRecord.objects.select_for_update(),
            pk=pk
        )

        if burial.status == 'Active':

            burial.status = 'Archived'

            burial.save(
                update_fields=['status']
            )

            sync_grave_status(burial.grave)

            messages.success(
                request,
                'Burial archived successfully.'
            )

        else:

            messages.error(
                request,
                'Only active burial records can be archived.'
            )

    return redirect(
        'burial_detail',
        pk=pk
    )


# =========================================================
# UPDATE BURIAL STATUS
# =========================================================

@admin_required
@require_POST
def burial_status_update(request, pk):

    with transaction.atomic():

        burial = get_object_or_404(
            BurialRecord.objects.select_for_update(),
            pk=pk
        )

        new_status = request.POST.get(
            'status',
            ''
        ).strip()

        if new_status not in ['Active', 'Archived']:

            messages.error(
                request,
                'Invalid burial status.'
            )

            return redirect('burial_list')

        if new_status == 'Active':

            conflict, error_message = (
                check_grave_reservation_conflict(
                    grave=burial.grave,
                    burial_date=burial.burial_date,
                    period_years=burial.period_years,
                    exclude_burial_id=burial.pk,
                )
            )

            if conflict:

                messages.error(
                    request,
                    error_message
                )

                return redirect('burial_list')

        burial.status = new_status

        burial.save(
            update_fields=['status']
        )

        sync_grave_status(burial.grave)

    messages.success(
        request,
        f'Burial status changed to {new_status} successfully.'
    )

    return redirect('burial_list')


# =========================================================
# BURIAL HISTORY
# =========================================================

@admin_required
def burial_history(request):

    burials = (
        BurialRecord.objects
        .select_related('deceased_person', 'grave')
        .exclude(status='Active')
        .order_by('-end_date')
    )

    query = request.GET.get('q', '').strip()

    if query:

        burials = burials.filter(
            Q(deceased_person__full_name__icontains=query)
            | Q(grave__grave_id__icontains=query)
        )

    return render(
        request,
        'burials/burial_history.html',
        {
            'burials': burials,
            'query': query,
        }
    )


# =========================================================
# GRAVE HISTORY
# =========================================================

@admin_required
def grave_history(request, pk):

    grave = get_object_or_404(
        Grave,
        pk=pk
    )

    burials = (
        BurialRecord.objects
        .filter(grave=grave)
        .select_related('deceased_person')
        .order_by('-burial_date')
    )

    return render(
        request,
        'graves/grave_history.html',
        {
            'grave': grave,
            'burials': burials,
        }
    )


# =========================================================
# DIGITAL GRAVE HISTORY TIMELINE
# =========================================================

@admin_required
def grave_history_timeline(request, pk):

    grave = get_object_or_404(
        Grave,
        pk=pk
    )

    timeline_events = []

    # BURIAL HISTORY

    burials = (
        BurialRecord.objects
        .filter(grave=grave)
        .select_related('deceased_person')
        .order_by('burial_date')
    )

    for burial in burials:

        timeline_events.append({

            'event_type': 'Burial',
            'title': 'Burial Event',
            'event_date': burial.burial_date,

            'description': (
                f'{burial.deceased_person.full_name} was buried '
                f'in Grave {grave.grave_id}.'
            ),

            'details': [
                f'Burial Period: {burial.period_years} years',
                f'End Date: {burial.end_date}',
                f'Burial Status: {burial.status}',
            ],

            'icon': 'bi-person-fill',
            'color': 'primary',
        })

    # PAYMENT HISTORY

    payments = (
        Payment.objects
        .filter(burial__grave=grave)
        .select_related('burial__deceased_person')
        .order_by('paid_date')
    )

    for payment in payments:

        timeline_events.append({

            'event_type': 'Payment',
            'title': 'Payment Received',
            'event_date': payment.paid_date,

            'description': (
                f'Payment received for '
                f'{payment.burial.deceased_person.full_name}.'
            ),

            'details': [
                f'Amount: {payment.amount}',
                f'Payment Method: {payment.method}',
                f'Notes: {payment.notes or "N/A"}',
            ],

            'icon': 'bi-cash-coin',
            'color': 'success',
        })

    # RENEWAL HISTORY

    renewals = (
        Renewal.objects
        .filter(burial__grave=grave)
        .select_related('burial__deceased_person')
        .order_by('created_at')
    )

    for renewal in renewals:

        timeline_events.append({

            'event_type': 'Renewal',
            'title': 'Grave Period Renewed',
            'event_date': renewal.created_at.date(),

            'description': (
                f'Renewal completed for '
                f'{renewal.burial.deceased_person.full_name}.'
            ),

            'details': [
                f'Extended Period: {renewal.years} years',
                f'Previous End Date: {renewal.old_end_date}',
                f'New End Date: {renewal.new_end_date}',
                f'Renewal Fee: {renewal.fee}',
            ],

            'icon': 'bi-arrow-repeat',
            'color': 'warning',
        })

    # BOOKING AND RESERVATION HISTORY

    bookings = (
        Booking.objects
        .filter(grave=grave)
        .select_related('customer', 'burial')
        .order_by('created_at')
    )

    for booking in bookings:

        timeline_events.append({

            'event_type': (
                'Future Reservation'
                if booking.reservation_type == 'Future'
                else 'Booking'
            ),

            'title': (
                'Future Grave Reservation'
                if booking.reservation_type == 'Future'
                else 'Grave Booking'
            ),

            'event_date': booking.created_at.date(),

            'description': (
                f'Request submitted for {booking.deceased_name}.'
            ),

            'details': [
                f'Customer: {booking.customer.username}',
                f'Burial Date: {booking.burial_date}',
                f'Reservation Type: {booking.get_reservation_type_display()}',
                f'Booking Status: {booking.status}',
                f'Total Fee: {booking.total_fee}',
            ],

            'icon': 'bi-calendar-check',
            'color': 'info',
        })

    timeline_events.sort(
        key=lambda event: event['event_date']
    )

    total_burials = burials.count()
    total_payments = payments.count()
    total_renewals = renewals.count()
    total_bookings = bookings.count()

    total_paid = sum(
        (payment.amount for payment in payments),
        0
    )

    context = {

        'grave': grave,

        'timeline_events': timeline_events,

        'total_burials': total_burials,
        'total_payments': total_payments,
        'total_renewals': total_renewals,
        'total_bookings': total_bookings,

        'total_paid': total_paid,
        'total_events': len(timeline_events),
    }

    return render(
        request,
        'graves/grave_history_timeline.html',
        context
    )


# =========================================================
# PAYMENT MANAGEMENT
# =========================================================

@admin_required
def payment_list(request):

    payments = (
        Payment.objects
        .select_related(
            'burial__deceased_person',
            'burial__grave'
        )
        .order_by('-paid_date')
    )

    total = sum(
        (payment.amount for payment in payments),
        0
    )

    return render(
        request,
        'payments/payment_list.html',
        {
            'payments': payments,
            'total': total,
        }
    )


@admin_required
def payment_create(request, pk):

    burial = get_object_or_404(
        BurialRecord,
        pk=pk
    )

    if request.method == 'POST':

        form = PaymentForm(request.POST)

        if form.is_valid():

            payment = form.save(commit=False)
            payment.burial = burial
            payment.save()

            messages.success(
                request,
                'Payment saved successfully.'
            )

            return redirect(
                'burial_detail',
                pk=pk
            )

    else:

        form = PaymentForm(
            initial={
                'amount': max(burial.balance(), 0),
                'paid_date': date.today(),
            }
        )

    return render(
        request,
        'master/simple_form.html',
        {
            'form': form,
            'title': 'Record Payment',

            'description': (
                f'{burial.deceased_person.full_name} - total fee '
                f'{burial.fee}, balance {burial.balance()}.'
            ),

            'button_text': 'Save Payment',
            'back_url': 'burial_detail',
            'back_pk': pk,
        }
    )


# =========================================================
# ADMIN BOOKING LIST
# =========================================================

@admin_required
def booking_list(request):

    bookings = (
        Booking.objects
        .select_related('customer', 'grave', 'burial')
        .order_by('-created_at')
    )

    status = request.GET.get(
        'status',
        ''
    ).strip()

    reservation_type = request.GET.get(
        'reservation_type',
        ''
    ).strip()

    valid_statuses = [
        choice[0]
        for choice in Booking.STATUS_CHOICES
    ]

    if status in valid_statuses:

        bookings = bookings.filter(
            status=status
        )

    else:

        status = ''

    if reservation_type in ['Regular', 'Future']:

        bookings = bookings.filter(
            reservation_type=reservation_type
        )

    else:

        reservation_type = ''

    return render(
        request,
        'bookings/admin_booking_list.html',
        {
            'bookings': bookings,
            'status': status,
            'reservation_type': reservation_type,

            'status_choices': Booking.STATUS_CHOICES,

            'reservation_type_choices': (
                Booking.RESERVATION_TYPE_CHOICES
            ),
        }
    )


# =========================================================
# ADMIN BOOKING DETAIL
# =========================================================

@admin_required
def booking_detail(request, pk):

    booking = get_object_or_404(
        Booking.objects.select_related(
            'customer',
            'grave',
            'burial'
        ),
        pk=pk
    )

    return render(
        request,
        'bookings/admin_booking_detail.html',
        {
            'booking': booking,
            'today': date.today(),
        }
    )


# =========================================================
# APPROVE BOOKING / FUTURE RESERVATION
# =========================================================

@admin_required
@require_POST
def booking_approve(request, pk):

    with transaction.atomic():

        booking = get_object_or_404(
            Booking.objects.select_for_update(),
            pk=pk
        )

        grave = get_object_or_404(
            Grave.objects.select_for_update(),
            pk=booking.grave_id
        )

        if booking.status != 'Pending':

            messages.error(
                request,
                'This booking was already processed.'
            )

            return redirect('booking_detail', pk=pk)

        if grave.status != 'Available':

            messages.error(
                request,
                'This grave is not available for booking.'
            )

            return redirect('booking_detail', pk=pk)

        conflict, error_message = check_grave_reservation_conflict(
            grave=grave,
            burial_date=booking.burial_date,
            period_years=booking.period_years,
            exclude_booking_id=booking.pk
        )

        if conflict:

            messages.error(request, error_message)

            return redirect('booking_detail', pk=pk)

        admin_note = request.POST.get(
            'admin_note',
            ''
        ).strip()

        # Approval only reserves the grave.
        # It does NOT create a deceased person or burial record.

        booking.status = 'Approved'
        booking.reservation_expiry = booking.burial_date
        booking.admin_note = admin_note

        booking.save(
            update_fields=[
                'status',
                'reservation_expiry',
                'admin_note',
                'updated_at',
            ]
        )

        messages.success(
            request,
            (
                f'Booking approved successfully. '
                f'Grave {grave.grave_id} is now reserved. '
                f'Complete the burial after it takes place.'
            )
        )

    return redirect('booking_detail', pk=pk)


# =========================================================
# COMPLETE FUTURE RESERVATION
# =========================================================

@admin_required
@require_POST
def reservation_complete(request, pk):

    with transaction.atomic():

        booking = get_object_or_404(
            Booking.objects.select_for_update(),
            pk=pk
        )

        grave = get_object_or_404(
            Grave.objects.select_for_update(),
            pk=booking.grave_id
        )

        if booking.status != 'Approved':

            messages.error(
                request,
                'Only approved bookings can be completed.'
            )

            return redirect('booking_detail', pk=pk)

        if booking.burial:

            messages.error(
                request,
                'A burial record is already linked to this booking.'
            )

            return redirect('booking_detail', pk=pk)

        if booking.burial_date > date.today():

            messages.error(
                request,
                'The selected burial date has not arrived yet.'
            )

            return redirect('booking_detail', pk=pk)

        conflict, error_message = check_grave_reservation_conflict(
            grave=grave,
            burial_date=booking.burial_date,
            period_years=booking.period_years,
            exclude_booking_id=booking.pk
        )

        if conflict:

            messages.error(request, error_message)

            return redirect('booking_detail', pk=pk)

        person = DeceasedPerson.objects.create(
            full_name=booking.deceased_name,
            birth_date=booking.birth_date,
            death_date=booking.death_date,
        )

        burial = BurialRecord.objects.create(
            deceased_person=person,
            grave=grave,
            burial_date=booking.burial_date,
            period_years=booking.period_years,
            end_date=add_years(
                booking.burial_date,
                booking.period_years
            ),
            fee=booking.total_fee,
            status='Active',
            notes=f'Created from booking #{booking.pk}.',
        )

        booking.burial = burial
        booking.status = 'Completed'

        booking.admin_note = (
            booking.admin_note
            + '\nBurial completed and burial record created.'
        ).strip()

        booking.save()

        sync_grave_status(grave)

        messages.success(
            request,
            (
                f'Burial completed successfully. '
                f'Grave {grave.grave_id} is now occupied.'
            )
        )

    return redirect('burial_detail', pk=burial.pk)


# =========================================================
# REJECT BOOKING / RESERVATION
# =========================================================

@admin_required
@require_POST
def booking_reject(request, pk):

    booking = get_object_or_404(
        Booking,
        pk=pk
    )

    if booking.status != 'Pending':

        messages.error(
            request,
            'This booking was already processed.'
        )

        return redirect(
            'booking_detail',
            pk=pk
        )

    note = request.POST.get(
        'admin_note',
        ''
    ).strip()

    if not note:

        messages.error(
            request,
            'Please write a reason for rejecting.'
        )

        return redirect(
            'booking_detail',
            pk=pk
        )

    booking.status = 'Rejected'
    booking.admin_note = note

    booking.save(
        update_fields=[
            'status',
            'admin_note',
            'updated_at',
        ]
    )

    messages.success(
        request,
        'Booking / reservation rejected.'
    )

    return redirect('booking_list')

# =========================================================
# ADMIN CANCEL BOOKING / RESERVATION
# =========================================================

@admin_required
@require_POST
def booking_cancel(request, pk):

    with transaction.atomic():

        booking = get_object_or_404(
            Booking.objects.select_for_update(),
            pk=pk
        )

        if booking.status not in ['Pending', 'Approved']:

            messages.error(
                request,
                'Only Pending or Approved bookings can be cancelled.'
            )

            return redirect('booking_list')

        # Protect actual burial records
        if booking.burial_id is not None:

            messages.error(
                request,
                'This booking already has a burial record and cannot be cancelled.'
            )

            return redirect('booking_list')

        admin_note = request.POST.get(
            'admin_note',
            ''
        ).strip()

        booking.status = 'Cancelled'

        booking.admin_note = (
            admin_note or 'Cancelled by administrator.'
        )

        booking.save(
            update_fields=[
                'status',
                'admin_note',
                'updated_at',
            ]
        )

        grave_id = booking.grave.grave_id
        booking_id = booking.pk

    messages.success(
        request,
        f'Booking #{booking_id} for grave {grave_id} was cancelled successfully.'
    )

    return redirect('booking_list')

# =========================================================
# ADMIN DELETE BOOKING
# =========================================================

@admin_required
@require_POST
def booking_delete(request, pk):

    with transaction.atomic():

        booking = get_object_or_404(
            Booking.objects.select_for_update(),
            pk=pk
        )

        if booking.status not in ['Rejected', 'Cancelled']:

            messages.error(
                request,
                'Only Rejected or Cancelled bookings can be deleted.'
            )

            return redirect('booking_list')

        booking_id = booking.pk
        deceased_name = booking.deceased_name

        # Remove the uploaded documents from disk as well.
        uploaded_files = [
            f for f in (booking.document, booking.extra_document) if f
        ]

        booking.delete()

        for uploaded_file in uploaded_files:
            uploaded_file.delete(save=False)

    messages.success(
        request,
        f'Booking #{booking_id} for {deceased_name} was deleted successfully.'
    )

    return redirect('booking_list')

# =========================================================
# CUSTOMER CREATE BOOKING
# =========================================================

@customer_required
def booking_create(request):

    if request.method == 'POST':

        form = BookingForm(request.POST, request.FILES)

        if form.is_valid():

            with transaction.atomic():

                grave = get_object_or_404(
                    Grave.objects.select_for_update(),
                    pk=form.cleaned_data['grave'].pk
                )

                burial_date = form.cleaned_data['burial_date']
                period_years = form.cleaned_data['period_years']

                reservation_type = form.cleaned_data[
                    'reservation_type'
                ]

                conflict, error_message = (
                    check_grave_reservation_conflict(
                        grave=grave,
                        burial_date=burial_date,
                        period_years=period_years
                    )
                )

                if conflict:

                    form.add_error(
                        'grave',
                        error_message
                    )

                elif (
                    reservation_type == 'Regular'
                    and grave.status != 'Available'
                ):

                    form.add_error(
                        'grave',
                        (
                            'This grave is currently occupied. '
                            'Please select another grave or choose '
                            'a future reservation.'
                        )
                    )

                else:

                    booking = form.save(commit=False)

                    booking.customer = request.user

                    booking.total_fee = (
                        grave.price_per_year * period_years
                    )

                    booking.reservation_expiry = None

                    booking.save()

                    if reservation_type == 'Future':

                        messages.success(
                            request,
                            (
                                'Your future grave reservation request '
                                'has been submitted successfully. '
                                'Please wait for Admin approval.'
                            )
                        )

                    else:

                        messages.success(
                            request,
                            (
                                'Your booking request was sent. '
                                'The administration will review it.'
                            )
                        )

                    return redirect('my_bookings')

    else:

        form = BookingForm(
            initial={
                'grave': request.GET.get('grave'),
            }
        )

    return render(
        request,
        'bookings/booking_form.html',
        {'form': form}
    )


# =========================================================
# CUSTOMER MY BOOKINGS
# =========================================================

@customer_required
def my_bookings(request):

    bookings = (
        Booking.objects
        .filter(customer=request.user)
        .select_related('grave', 'burial')
        .order_by('-created_at')
    )

    return render(
        request,
        'bookings/my_bookings.html',
        {'bookings': bookings}
    )


# =========================================================
# CUSTOMER CANCEL BOOKING / RESERVATION
# =========================================================

@customer_required
@require_POST
def customer_booking_cancel(request, pk):

    with transaction.atomic():

        booking = get_object_or_404(
            Booking.objects.select_for_update(),
            pk=pk,
            customer=request.user
        )

        if booking.status == 'Pending':

            booking.status = 'Cancelled'

            booking.save(
                update_fields=[
                    'status',
                    'updated_at',
                ]
            )

            messages.success(
                request,
                'Your booking request was cancelled.'
            )

        elif (
            booking.reservation_type == 'Future'
            and booking.status == 'Approved'
            and booking.burial_id is None
        ):

            booking.status = 'Cancelled'

            booking.save(
                update_fields=[
                    'status',
                    'updated_at',
                ]
            )

            messages.success(
                request,
                'Your future reservation was cancelled.'
            )

        else:

            messages.error(
                request,
                (
                    'This booking cannot be cancelled here. '
                    'Please contact the administration.'
                )
            )

    return redirect('my_bookings')


# =========================================================
# CUSTOMER MY GRAVES
# =========================================================

@customer_required
def my_graves(request):

    bookings = (
        Booking.objects
        .filter(
            customer=request.user,
            status__in=['Approved', 'Completed'],
            burial__isnull=False
        )
        .select_related(
            'burial__deceased_person',
            'burial__grave'
        )
        .order_by('-created_at')
    )

    return render(
        request,
        'bookings/my_graves.html',
        {'bookings': bookings}
    )


# =========================================================
# CUSTOMER MAINTENANCE REQUEST
# =========================================================

@customer_required
def maintenance_request_create(request):

    # Get graves from this customer's approved/completed bookings.
    # burial__isnull=False is intentionally removed.
    customer_grave_ids = (
        Booking.objects
        .filter(
            customer=request.user,
            status__in=['Approved', 'Completed']
        )
        .values_list('grave_id', flat=True)
        .distinct()
    )

    allowed_graves = (
        Grave.objects
        .filter(pk__in=customer_grave_ids)
        .order_by('section', 'grave_id')
    )

    if request.method == 'POST':

        form = MaintenanceRequestForm(
            request.POST,
            request.FILES
        )

        # Restrict the dropdown to this customer's graves.
        form.fields['grave'].queryset = allowed_graves

        if form.is_valid():

            maintenance = form.save(commit=False)
            maintenance.customer = request.user
            maintenance.save()

            messages.success(
                request,
                'Your maintenance request has been submitted successfully.'
            )

            return redirect('my_maintenance_requests')

    else:

        form = MaintenanceRequestForm()

        form.fields['grave'].queryset = allowed_graves

    return render(
        request,
        'maintenance/maintenance_form.html',
        {
            'form': form,
            'title': 'Submit Maintenance Request',
            'allowed_grave_count': allowed_graves.count(),
        }
    )


# =========================================================
# CUSTOMER MY MAINTENANCE REQUESTS
# =========================================================

@customer_required
def my_maintenance_requests(request):

    maintenance_requests = (
        MaintenanceRequest.objects
        .filter(customer=request.user)
        .select_related('grave')
        .order_by('-created_at')
    )

    return render(
        request,
        'maintenance/my_maintenance_requests.html',
        {
            'maintenance_requests': maintenance_requests,
        }
    )

# =========================================================
# CUSTOMER MAINTENANCE REQUEST DETAIL
# =========================================================

@customer_required
def customer_maintenance_detail(request, pk):

    maintenance = get_object_or_404(
        MaintenanceRequest.objects.select_related(
            'customer',
            'grave'
        ),
        pk=pk,
        customer=request.user
    )

    return render(
        request,
        'maintenance/maintenance_detail.html',
        {
            'maintenance': maintenance,
            'is_admin': False,
        }
    )


# =========================================================
# ADMIN MAINTENANCE REQUEST LIST
# =========================================================

@admin_required
def admin_maintenance_list(request):

    maintenance_requests = (
        MaintenanceRequest.objects
        .select_related('customer', 'grave')
        .order_by('-created_at')
    )

    query = request.GET.get('q', '').strip()
    selected_status = request.GET.get('status', '').strip()

    if query:

        maintenance_requests = maintenance_requests.filter(
            Q(grave__grave_id__icontains=query)
            | Q(customer__username__icontains=query)
            | Q(category__icontains=query)
            | Q(description__icontains=query)
        )

    valid_statuses = [
        choice[0]
        for choice in MaintenanceRequest.STATUS_CHOICES
    ]

    if selected_status in valid_statuses:

        maintenance_requests = maintenance_requests.filter(
            status=selected_status
        )

    else:

        selected_status = ''

    context = {
        'maintenance_requests': maintenance_requests,
        'query': query,
        'selected_status': selected_status,
        'status_choices': MaintenanceRequest.STATUS_CHOICES,
        'pending_count': MaintenanceRequest.objects.filter(status='Pending').count(),
        'in_progress_count': MaintenanceRequest.objects.filter(status='In Progress').count(),
        'completed_count': MaintenanceRequest.objects.filter(status='Completed').count(),
    }

    return render(
        request,
        'maintenance/admin_maintenance_list.html',
        context
    )


# =========================================================
# ADMIN MAINTENANCE REQUEST DETAIL / UPDATE
# =========================================================

# =========================================================
# ADMIN MAINTENANCE REQUEST DETAIL / UPDATE
# =========================================================

@admin_required
def admin_maintenance_detail(request, pk):

    maintenance = get_object_or_404(
        MaintenanceRequest.objects.select_related(
            'customer',
            'grave'
        ),
        pk=pk
    )

    if request.method == 'POST':

        new_status = request.POST.get(
            'status',
            ''
        ).strip()

        admin_note = request.POST.get(
            'admin_note',
            ''
        ).strip()

        valid_statuses = [
            choice[0]
            for choice in MaintenanceRequest.STATUS_CHOICES
        ]

        if new_status not in valid_statuses:

            messages.error(
                request,
                'Please select a valid maintenance status.'
            )

        else:

            maintenance.status = new_status
            maintenance.admin_note = admin_note

            maintenance.save(
                update_fields=[
                    'status',
                    'admin_note',
                    'updated_at',
                ]
            )

            messages.success(
                request,
                'Maintenance request updated successfully.'
            )

            return redirect(
                'admin_maintenance_detail',
                pk=maintenance.pk
            )

    return render(
        request,
        'maintenance/maintenance_detail.html',
        {
            'maintenance': maintenance,
            'status_choices': MaintenanceRequest.STATUS_CHOICES,
            'is_admin': True,
        }
    )


# =========================================================
# ADMIN DELETE MAINTENANCE REQUEST
# =========================================================

@admin_required
@require_POST
def admin_maintenance_delete(request, pk):

    maintenance = get_object_or_404(
        MaintenanceRequest,
        pk=pk
    )

    maintenance.delete()

    messages.success(
        request,
        'Maintenance request deleted successfully.'
    )

    return redirect('admin_maintenance_list')




# =========================================================
# FAMILY GRAVE REQUESTS
# =========================================================

# CUSTOMER: CREATE FAMILY GRAVE REQUEST

@customer_required
def family_grave_request_create(request):

    if request.method == 'POST':

        form = FamilyGraveRequestForm(request.POST)

        if form.is_valid():

            # Get selected grave IDs from the map.
            # The hidden input sends comma-separated IDs.
            selected_grave_ids = request.POST.get(
                'selected_grave_ids',
                ''
            )

            try:
                selected_ids = [
                    int(grave_id)
                    for grave_id in selected_grave_ids.split(',')
                    if grave_id.strip()
                ]
            except ValueError:
                selected_ids = []

            requested_count = form.cleaned_data['requested_graves']

            # Check the number of selected graves.
            if len(selected_ids) != requested_count:

                form.add_error(
                    None,
                    f'Please select exactly {requested_count} graves '
                    f'on the graveyard map.'
                )

            # Prevent duplicate selections.
            elif len(selected_ids) != len(set(selected_ids)):

                form.add_error(
                    None,
                    'Duplicate grave selections are not allowed.'
                )

            else:

                # Check whether all selected graves are available.
                available_graves = get_family_allocatable_graves().filter(
                    pk__in=selected_ids
                )

                if available_graves.count() != requested_count:

                    form.add_error(
                        None,
                        'One or more selected graves are no longer '
                        'available. Please select different graves.'
                    )

                else:

                    # Save family request.
                    family_request = form.save(commit=False)

                    family_request.customer = request.user
                    family_request.status = 'Pending'

                    family_request.save()

                    # Save customer's selected graves.
                    family_request.requested_grave_selections.set(
                        available_graves
                    )

                    messages.success(
                        request,
                        'Your family grave request has been submitted. '
                        'Please wait for Admin review and approval.'
                    )

                    return redirect('my_family_grave_requests')

    else:

        form = FamilyGraveRequestForm()

    return render(
        request,
        'family_graves/family_grave_request_form.html',
        {
            'form': form,
            'title': 'Request Family Graves'
        }
    )


# CUSTOMER: VIEW OWN FAMILY GRAVE REQUESTS

@customer_required
def my_family_grave_requests(request):

    family_requests = (
        FamilyGraveRequest.objects
        .filter(customer=request.user)
        .prefetch_related('family_group__graves')
        .order_by('-created_at')
    )

    return render(
        request,
        'family_graves/my_family_grave_requests.html',
        {
            'family_requests': family_requests
        }
    )


# CUSTOMER: FAMILY GRAVE REQUEST DETAILS

@customer_required
def customer_family_grave_detail(request, pk):

    family_request = get_object_or_404(
        FamilyGraveRequest.objects
        .filter(customer=request.user)
        .select_related('reviewed_by')
        .prefetch_related('family_group__graves'),
        pk=pk
    )

    return render(
        request,
        'family_graves/customer_family_grave_detail.html',
        {
            'family_request': family_request
        }
    )


# CUSTOMER: CANCEL PENDING FAMILY GRAVE REQUEST

@customer_required
@require_POST
def family_grave_request_cancel(request, pk):

    with transaction.atomic():

        family_request = get_object_or_404(
            FamilyGraveRequest.objects.select_for_update(),
            pk=pk,
            customer=request.user
        )

        if family_request.status != 'Pending':

            messages.error(
                request,
                'Only pending family grave requests can be cancelled.'
            )

        else:

            family_request.status = 'Cancelled'
            family_request.save(
                update_fields=['status', 'updated_at']
            )

            messages.success(
                request,
                'Family grave request cancelled.'
            )

    return redirect('my_family_grave_requests')


# =========================================================
# ADMIN FAMILY GRAVE MANAGEMENT
# =========================================================

# ADMIN: VIEW ALL FAMILY GRAVE REQUESTS

@admin_required
def admin_family_grave_requests(request):

    family_requests = (
        FamilyGraveRequest.objects
        .select_related('customer', 'reviewed_by')
        .order_by('-created_at')
    )

    selected_status = request.GET.get('status', '').strip()

    valid_statuses = [
        choice[0]
        for choice in FamilyGraveRequest.STATUS_CHOICES
    ]

    if selected_status in valid_statuses:

        family_requests = family_requests.filter(
            status=selected_status
        )

    else:
        selected_status = ''

    query = request.GET.get('q', '').strip()

    if query:

        family_requests = family_requests.filter(
            Q(family_name__icontains=query)
            | Q(customer__username__icontains=query)
            | Q(contact_number__icontains=query)
        )

    return render(
        request,
        'family_graves/admin_family_grave_requests.html',
        {
            'family_requests': family_requests,
            'selected_status': selected_status,
            'status_choices': FamilyGraveRequest.STATUS_CHOICES,
            'query': query,
            'pending_count': FamilyGraveRequest.objects.filter(
                status='Pending'
            ).count(),
        }
    )


# GET AVAILABLE GRAVES FOR FAMILY ALLOCATION

def get_family_allocatable_graves():

    return (
        Grave.objects
        .filter(status='Available')
        .exclude(
            burial_records__status__in=['Active', 'Renewed']
        )
        .exclude(
            bookings__status='Approved'
        )
        .exclude(
            family_groups__isnull=False
        )
        .distinct()
        .order_by(
            'section',
            'row',
            'column',
            'grave_id'
        )
    )


# ADMIN: APPROVE FAMILY GRAVE REQUEST

@admin_required
def admin_family_grave_approve(request, pk):

    family_request = get_object_or_404(
        FamilyGraveRequest,
        pk=pk
    )

    if family_request.status != 'Pending':

        messages.error(
            request,
            'This family grave request has already been processed.'
        )

        return redirect('admin_family_grave_requests')

    if request.method == 'POST':

        form = FamilyGraveApprovalForm(
            request.POST,
            family_request=family_request
        )

        if form.is_valid():

            selected_ids = list(
                form.cleaned_data['graves'].values_list(
                    'pk',
                    flat=True
                )
            )

            admin_note = form.cleaned_data.get(
                'admin_note',
                ''
            ).strip()

            try:

                with transaction.atomic():

                    locked_request = get_object_or_404(
                        FamilyGraveRequest.objects.select_for_update(),
                        pk=pk
                    )

                    if locked_request.status != 'Pending':

                        raise ValueError(
                            'This request has already been processed.'
                        )

                    selected_graves = list(
                        Grave.objects.select_for_update()
                        .filter(pk__in=selected_ids)
                        .order_by('pk')
                    )

                    if len(selected_graves) != locked_request.requested_graves:

                        raise ValueError(
                            'The selected graves are no longer available. '
                            'Please review the allocation again.'
                        )

                    available_ids = set(
                        get_family_allocatable_graves()
                        .filter(pk__in=selected_ids)
                        .values_list('pk', flat=True)
                    )

                    if available_ids != set(selected_ids):

                        raise ValueError(
                            'One or more selected graves are no longer '
                            'available. Please choose different graves.'
                        )

                    group = FamilyGraveGroup.objects.create(
                        family_request=locked_request,
                        customer=locked_request.customer,
                        family_name=locked_request.family_name,
                    )

                    group.graves.set(selected_graves)

                    locked_request.status = 'Approved'
                    locked_request.admin_note = admin_note
                    locked_request.reviewed_by = request.user
                    locked_request.reviewed_at = timezone.now()

                    locked_request.save(
                        update_fields=[
                            'status',
                            'admin_note',
                            'reviewed_by',
                            'reviewed_at',
                            'updated_at'
                        ]
                    )

                messages.success(
                    request,
                    f'Family grave request approved. '
                    f'{len(selected_graves)} graves allocated to '
                    f'{family_request.family_name}.'
                )

                return redirect('admin_family_grave_requests')

            except ValueError as exc:

                form.add_error(None, str(exc))

    else:

        form = FamilyGraveApprovalForm(
            family_request=family_request
        )

    return render(
        request,
        'family_graves/admin_family_grave_approve.html',
        {
            'form': form,
            'family_request': family_request,
            'available_grave_count': get_family_allocatable_graves().count(),
        }
    )


# ADMIN: REJECT FAMILY GRAVE REQUEST

@admin_required
@require_POST
def admin_family_grave_reject(request, pk):

    with transaction.atomic():

        family_request = get_object_or_404(
            FamilyGraveRequest.objects.select_for_update(),
            pk=pk
        )

        if family_request.status != 'Pending':

            messages.error(
                request,
                'This family grave request has already been processed.'
            )

            return redirect('admin_family_grave_requests')

        admin_note = request.POST.get(
            'admin_note',
            ''
        ).strip()

        if not admin_note:

            messages.error(
                request,
                'Please provide a reason for rejecting this request.'
            )

            return redirect('admin_family_grave_requests')

        family_request.status = 'Rejected'
        family_request.admin_note = admin_note
        family_request.reviewed_by = request.user
        family_request.reviewed_at = timezone.now()

        family_request.save(
            update_fields=[
                'status',
                'admin_note',
                'reviewed_by',
                'reviewed_at',
                'updated_at'
            ]
        )

    messages.success(
        request,
        'Family grave request rejected.'
    )

    return redirect('admin_family_grave_requests')

# =========================================================
# VIEW FAMILY GRAVE REQUEST DETAILS
# =========================================================

@admin_required
def admin_family_grave_detail(request, pk):

    family_request = get_object_or_404(
        FamilyGraveRequest.objects.select_related(
            'customer',
            'reviewed_by'
        ),
        pk=pk
    )

    family_group = FamilyGraveGroup.objects.filter(
        family_request=family_request
    ).prefetch_related('graves').first()

    context = {
        'family_request': family_request,
        'family_group': family_group,
    }

    return render(
        request,
        'family_graves/admin_family_grave_detail.html',
        context
    )

# =========================================================
# STAFF LIST
# ONLY ADMIN CAN ACCESS
# =========================================================

@admin_required
def staff_list(request):

    staff_members = CustomUser.objects.filter(
        role='Staff'
    ).order_by('first_name', 'last_name')

    context = {
        'staff_members': staff_members,
        'total_staff': staff_members.count(),
        'active_staff': staff_members.filter(is_active=True).count(),
        'inactive_staff': staff_members.filter(is_active=False).count(),
    }

    return render(
        request,
        'staff/staff_list.html',
        context
    )

# =========================================================
# ADMIN TASK MANAGEMENT
# =========================================================

@admin_required
def admin_task_management(request):

    if request.method == 'POST':

        form = StaffTaskForm(request.POST)

        if form.is_valid():

            task = form.save(commit=False)

            task.assigned_by = request.user

            task.save()

            messages.success(
                request,
                'Task assigned to staff successfully.'
            )

            return redirect('admin_task_management')

    else:
        form = StaffTaskForm()

    tasks = StaffTask.objects.select_related(
        'assigned_to',
        'assigned_by'
    ).all()

    context = {
        'form': form,
        'tasks': tasks,
        'total_tasks': tasks.count(),
        'pending_tasks': tasks.filter(
            status='Pending'
        ).count(),
        'in_progress_tasks': tasks.filter(
            status='In Progress'
        ).count(),
        'completed_tasks': tasks.filter(
            status='Completed'
        ).count(),
    }

    return render(
        request,
        'staff/admin_task_management.html',
        context
    )

# =========================================================
# STAFF DASHBOARD
# =========================================================

@login_required
def staff_dashboard_view(request):

    if request.user.role != 'Staff':
        return redirect(role_dashboard(request.user))

    context = {
        'staff_member': request.user,
    }

    return render(
        request,
        'staff/staff_dashboard.html',
        context
    )


# =========================================================
# PUBLIC WEBSITE (NO LOGIN NEEDED)
# =========================================================
#
# Visitors can read about the system, its services and the
# contact details, and look at the public graveyard map.
# Every service that creates or changes something (booking,
# requests, payments) is still protected by login.


# Contact details shown on the public home page.
# Change these values to your real office details.
PUBLIC_CONTACT = {
    'office_name': 'Digital Graveyard Management Office',
    'address': 'Graveyard Office, Main Gate, Dhaka, Bangladesh',
    'phone': '+880 1700-000000',
    'email': 'info@digitalgraveyard.com',
    'office_hours': 'Saturday to Thursday, 9:00 AM to 5:00 PM',
}


# Services listed on the public home page.
# url_name is the page the visitor goes to when they choose
# the service. Pages that need an account ask the visitor to
# log in first and then return them to that page.
PUBLIC_SERVICES = [
    {
        'icon': 'bi-map',
        'title': 'Interactive Graveyard Map',
        'description': (
            'See every section of the graveyard and which graves '
            'are available, booked or occupied.'
        ),
        'requirements': [
            'No account needed',
        ],
        'url_name': 'public_graveyard_map',
        'login_required': False,
        'button_text': 'View the Map',
    },
    {
        'icon': 'bi-calendar-check',
        'title': 'Grave Booking',
        'description': (
            'Choose an available grave and send a booking request '
            'for a burial. The administration reviews every request.'
        ),
        'requirements': [
            'Customer account',
            'Name, death date and burial date of the deceased',
            'Burial period in years (1, 5, 10 or custom)',
            'Contact phone number',
        ],
        'url_name': 'booking_create',
        'login_required': True,
        'button_text': 'Book a Grave',
    },
    {
        'icon': 'bi-hourglass-split',
        'title': 'Future Grave Reservation',
        'description': (
            'Reserve a grave in advance for a future date, so the '
            'place is kept for your family when it is needed.'
        ),
        'requirements': [
            'Customer account',
            'Planned burial date and period',
            'Admin approval',
        ],
        'url_name': 'booking_create',
        'login_required': True,
        'button_text': 'Reserve a Grave',
    },
    {
        'icon': 'bi-people',
        'title': 'Family Grave Request',
        'description': (
            'Request several graves together so family members '
            'can rest side by side.'
        ),
        'requirements': [
            'Customer account',
            'Family name and number of graves',
            'Contact number',
        ],
        'url_name': 'family_grave_request_create',
        'login_required': True,
        'button_text': 'Request Family Graves',
    },
    {
        'icon': 'bi-tools',
        'title': 'Grave Maintenance',
        'description': (
            'Ask for grass cutting, cleaning, repair, painting or '
            'boundary repair of a grave and follow its progress.'
        ),
        'requirements': [
            'Customer account',
            'Grave and type of work',
            'Short description (photo optional)',
        ],
        'url_name': 'maintenance_request_create',
        'login_required': True,
        'button_text': 'Request Maintenance',
    },
    {
        'icon': 'bi-search',
        'title': 'Grave Search',
        'description': (
            'Find a grave by its ID, section or the name of the '
            'person buried there.'
        ),
        'requirements': [
            'Customer account',
        ],
        'url_name': 'customer_grave_search',
        'login_required': True,
        'button_text': 'Search Graves',
    },
    {
        'icon': 'bi-receipt',
        'title': 'My Graves, Fees and Payments',
        'description': (
            'Follow your approved graves, the days left in each '
            'burial period, the total fee, the amount paid and the balance.'
        ),
        'requirements': [
            'Customer account',
            'An approved booking',
        ],
        'url_name': 'my_graves',
        'login_required': True,
        'button_text': 'View My Graves',
    },
    {
        'icon': 'bi-arrow-repeat',
        'title': 'Burial Renewal',
        'description': (
            'Extend a burial period before it ends. Every renewal '
            'is saved in the burial history.'
        ),
        'requirements': [
            'Customer account',
            'Contact the office to renew',
        ],
        'url_name': 'my_graves',
        'login_required': True,
        'button_text': 'Check My Burial Periods',
    },
    {
        'icon': 'bi-qr-code',
        'title': 'QR Grave Identification',
        'description': (
            'Every grave has its own QR code. Scan it at the grave '
            'to open that grave\'s public information page.'
        ),
        'requirements': [
            'A phone camera',
            'No account needed',
        ],
        'url_name': '',
        'login_required': False,
        'button_text': '',
    },
]


# Steps shown in the "How it works" part of the home page.
PUBLIC_STEPS = [
    {
        'title': 'Explore',
        'text': (
            'Read about our services and look at the graveyard map '
            'without an account.'
        ),
    },
    {
        'title': 'Create an account',
        'text': (
            'Register as a customer, or log in if you already '
            'have an account.'
        ),
    },
    {
        'title': 'Send your request',
        'text': (
            'Book a grave, reserve one for the future, or ask for '
            'family graves or maintenance.'
        ),
    },
    {
        'title': 'Follow the progress',
        'text': (
            'The administration reviews your request. Follow its '
            'status, fees and payments from your dashboard.'
        ),
    },
]


def build_public_grave_map():

    # Builds the public map with safe information only.
    # It never includes the deceased person's name, personal
    # details, customer details, payments or grave notes.

    graves = list(
        Grave.objects.all().order_by(
            'section',
            'grave_id'
        )
    )

    # Latest active burial of each grave (same rule as
    # get_active_burial: newest created_at wins).
    active_burials = {}

    for burial in (
        BurialRecord.objects
        .filter(status='Active')
        .order_by('created_at')
    ):
        active_burials[burial.grave_id] = burial

    # Graves with an approved booking that has no burial yet.
    booked_grave_ids = set(
        Booking.objects
        .filter(
            status='Approved',
            burial__isnull=True
        )
        .values_list('grave_id', flat=True)
    )

    sections = {}

    counts = {
        'Available': 0,
        'Booked': 0,
        'Occupied': 0,
    }

    for grave in graves:

        burial = active_burials.get(grave.pk)

        if burial:
            map_status = 'Occupied'

        elif grave.pk in booked_grave_ids:
            map_status = 'Booked'

        else:
            map_status = 'Available'

        counts[map_status] += 1

        item = {
            'pk': grave.pk,
            'grave_id': grave.grave_id,
            'section': grave.section,
            'row': grave.row,
            'column': grave.column,
            'map_status': map_status,
            'burial_date': '',
            'period_years': '',
            'sort_key': (
                grave_number(grave),
                grave.grave_id
            ),
        }

        # Occupied graves also show burial date and period.
        if burial:

            item['burial_date'] = burial.burial_date
            item['period_years'] = burial.period_years

        section_name = (
            (grave.section or '').strip().upper()
            or 'Unassigned'
        )

        sections.setdefault(
            section_name,
            []
        ).append(item)

    section_list = []

    for section_name in sorted(sections):

        items = sorted(
            sections[section_name],
            key=lambda item: item['sort_key']
        )

        section_list.append({
            'grouper': section_name,
            'list': items,
        })

    stats = {
        'total_graves': len(graves),
        'available_graves': counts['Available'],
        'booked_graves': counts['Booked'],
        'occupied_graves': counts['Occupied'],
        'total_sections': len(section_list),
    }

    return section_list, stats


def public_context(request):

    # Values every public page needs (navigation buttons).

    context = {
        'contact': PUBLIC_CONTACT,
        'dashboard_url': '',
    }

    if request.user.is_authenticated:

        context['dashboard_url'] = reverse(
            role_dashboard(request.user)
        )

    return context


def public_home(request):

    section_list, stats = build_public_grave_map()

    services = []

    for service in PUBLIC_SERVICES:

        item = dict(service)

        item['url'] = (
            reverse(service['url_name'])
            if service['url_name']
            else ''
        )

        services.append(item)

    context = public_context(request)

    context.update({
        'services': services,
        'steps': PUBLIC_STEPS,
        'stats': stats,
    })

    return render(
        request,
        'public/home.html',
        context
    )


def public_graveyard_map(request):

    section_list, stats = build_public_grave_map()

    context = public_context(request)

    context.update({
        'section_list': section_list,
        'stats': stats,
    })

    return render(
        request,
        'public/graveyard_map.html',
        context
    )



# =========================================================
# BOOKING DOCUMENTS (NID / CERTIFICATES)
# =========================================================
#
# Documents are private. Only an Admin, or the customer who
# sent the booking, can open them.

@login_required
def booking_document(request, pk, which):

    booking = get_object_or_404(Booking, pk=pk)

    allowed = (
        request.user.role == 'Admin'
        or booking.customer_id == request.user.pk
    )

    if not allowed:
        raise Http404('Document not found.')

    if which == 'main':
        uploaded_file = booking.document

    elif which == 'extra':
        uploaded_file = booking.extra_document

    else:
        raise Http404('Document not found.')

    if not uploaded_file:
        raise Http404('Document not found.')

    try:
        file_handle = uploaded_file.open('rb')

    except FileNotFoundError:
        raise Http404('Document not found.')

    response = FileResponse(
        file_handle,
        filename=f'booking_{booking.pk}_{which}{uploaded_file.name[uploaded_file.name.rfind("."):]}',
    )

    # Do not let the browser or other sites keep a copy.
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'

    return response


# =========================================================
# ADMIN STAFF SALARY MANAGEMENT
# =========================================================

@admin_required
def staff_salary_management(request):

    staff_members = CustomUser.objects.filter(
        role='Staff'
    ).order_by('first_name', 'last_name', 'username')

    context = {
        'staff_members': staff_members,
        'total_staff': staff_members.count(),
        'total_monthly_salary': sum(
            (staff.monthly_salary for staff in staff_members),
            0
        ),
    }

    return render(
        request,
        'staff/staff_salary_management.html',
        context
    )


# =========================================================
# ADMIN UPDATE STAFF MONTHLY SALARY
# =========================================================

@admin_required
def staff_salary_update(request, pk):

    staff = get_object_or_404(
        CustomUser,
        pk=pk,
        role='Staff'
    )

    if request.method == 'POST':

        form = StaffSalaryForm(
            request.POST,
            instance=staff
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                f'Monthly salary for {staff.username} updated successfully.'
            )

            return redirect('staff_salary_management')

    else:

        form = StaffSalaryForm(instance=staff)

    return render(
        request,
        'staff/staff_salary_form.html',
        {
            'form': form,
            'staff': staff,
            'title': 'Update Staff Monthly Salary',
        }
    )


# =========================================================
# ADMIN MONTHLY SALARY MANAGEMENT
# =========================================================

@admin_required
def staff_payment_management(request):

    if request.method == 'POST':

        action = request.POST.get('action', '').strip()

        # GENERATE MONTHLY SALARY RECORDS

        if action == 'generate':

            try:
                month = int(request.POST.get('month', 0))
                year = int(request.POST.get('year', 0))

            except (TypeError, ValueError):

                messages.error(
                    request,
                    'Please select a valid month and year.'
                )

                return redirect('staff_payment_management')

            if month < 1 or month > 12 or year < 2000:

                messages.error(
                    request,
                    'Please enter a valid salary month and year.'
                )

                return redirect('staff_payment_management')

            staff_members = CustomUser.objects.filter(
                role='Staff',
                is_active=True,
                monthly_salary__gt=0
            )

            created_count = 0
            existing_count = 0

            for staff in staff_members:

                record, created = StaffSalaryPayment.objects.get_or_create(
                    staff=staff,
                    month=month,
                    year=year,
                    defaults={
                        'salary_amount': staff.monthly_salary,
                        'status': 'Unpaid',
                    }
                )

                if created:
                    created_count += 1
                else:
                    existing_count += 1

            messages.success(
                request,
                (
                    f'{created_count} salary records generated successfully. '
                    f'{existing_count} records already existed and were skipped.'
                )
            )

            return redirect('staff_payment_management')

        # MARK A MONTHLY SALARY RECORD AS PAID

        elif action == 'mark_paid':

            record_id = request.POST.get('record_id')

            salary_record = get_object_or_404(
                StaffSalaryPayment,
                pk=record_id
            )

            if salary_record.status == 'Paid':

                messages.info(
                    request,
                    'This salary record has already been marked as paid.'
                )

                return redirect('staff_payment_management')

            paid_date_value = request.POST.get('paid_date', '').strip()
            payment_method = request.POST.get(
                'payment_method',
                ''
            ).strip()

            try:
                paid_date = (
                    date.fromisoformat(paid_date_value)
                    if paid_date_value
                    else date.today()
                )

            except ValueError:

                messages.error(
                    request,
                    'Please enter a valid payment date.'
                )

                return redirect('staff_payment_management')

            if payment_method not in [
                'Cash',
                'Bank Transfer',
                'Mobile Banking',
            ]:

                messages.error(
                    request,
                    'Please select a valid payment method.'
                )

                return redirect('staff_payment_management')

            salary_record.status = 'Paid'
            salary_record.paid_date = paid_date
            salary_record.payment_method = payment_method

            salary_record.save(
                update_fields=[
                    'status',
                    'paid_date',
                    'payment_method',
                ]
            )

            messages.success(
                request,
                'Staff salary marked as paid successfully.'
            )

            return redirect('staff_payment_management')

    salary_records = (
        StaffSalaryPayment.objects
        .select_related('staff')
        .all()
        .order_by('-year', '-month', 'staff__username')
    )

    context = {
        'salary_records': salary_records,

        'total_records': salary_records.count(),

        'paid_count': salary_records.filter(
            status='Paid'
        ).count(),

        'unpaid_count': salary_records.filter(
            status='Unpaid'
        ).count(),

        'total_paid': sum(
            (
                record.salary_amount
                for record in salary_records
                if record.status == 'Paid'
            ),
            0
        ),

        'total_unpaid': sum(
            (
                record.salary_amount
                for record in salary_records
                if record.status == 'Unpaid'
            ),
            0
        ),

        'today': date.today(),

        'month_choices': StaffSalaryPayment.MONTH_CHOICES,
    }

    return render(
        request,
        'staff/staff_payment_management.html',
        context
    )


# =========================================================
# ADMIN SALARY PAYMENT HISTORY
# =========================================================

@admin_required
def staff_payment_history(request):

    salary_records = (
        StaffSalaryPayment.objects
        .select_related('staff')
        .all()
        .order_by('-year', '-month', 'staff__username')
    )

    selected_staff = request.GET.get('staff', '').strip()
    selected_status = request.GET.get('status', '').strip()
    selected_year = request.GET.get('year', '').strip()

    if selected_staff:

        salary_records = salary_records.filter(
            staff_id=selected_staff
        )

    if selected_status in ['Paid', 'Unpaid']:

        salary_records = salary_records.filter(
            status=selected_status
        )

    else:

        selected_status = ''

    if selected_year:

        try:
            selected_year = int(selected_year)

            salary_records = salary_records.filter(
                year=selected_year
            )

        except ValueError:
            selected_year = ''

    staff_members = CustomUser.objects.filter(
        role='Staff'
    ).order_by('first_name', 'username')

    context = {
        'salary_records': salary_records,
        'staff_members': staff_members,
        'selected_staff': selected_staff,
        'selected_status': selected_status,
        'selected_year': selected_year,
    }

    return render(
        request,
        'staff/staff_payment_history.html',
        context
    )


# =========================================================
# STAFF: VIEW OWN MONTHLY SALARY HISTORY
# =========================================================

@staff_required
def staff_salary_history(request):

    salary_records = (
        StaffSalaryPayment.objects
        .filter(staff=request.user)
        .order_by('-year', '-month')
    )

    context = {
        'salary_records': salary_records,

        'total_records': salary_records.count(),

        'paid_count': salary_records.filter(
            status='Paid'
        ).count(),

        'unpaid_count': salary_records.filter(
            status='Unpaid'
        ).count(),

        'total_paid': sum(
            (
                record.salary_amount
                for record in salary_records
                if record.status == 'Paid'
            ),
            0
        ),

        'total_unpaid': sum(
            (
                record.salary_amount
                for record in salary_records
                if record.status == 'Unpaid'
            ),
            0
        ),

        'monthly_salary': request.user.monthly_salary,
    }

    return render(
        request,
        'staff/staff_salary_history.html',
        context
    )


# =========================================================
# ADMIN: EDIT STAFF ACCOUNT
# =========================================================

@admin_required
def staff_edit(request, pk):

    staff = get_object_or_404(
        CustomUser,
        pk=pk,
        role='Staff'
    )

    if request.method == 'POST':

        form = StaffUpdateForm(
            request.POST,
            instance=staff
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                f'Staff account for {staff.get_full_name()} updated successfully.'
            )

            return redirect('staff_list')

    else:

        form = StaffUpdateForm(instance=staff)

    return render(
        request,
        'staff/staff_edit_form.html',
        {
            'form': form,
            'staff': staff,
            'title': 'Edit Staff Account',
        }
    )


# =========================================================
# ADMIN: DEACTIVATE / REACTIVATE STAFF
# =========================================================

@admin_required
def staff_toggle_status(request, pk):

    if request.method != 'POST':

        return redirect('staff_list')

    staff = get_object_or_404(
        CustomUser,
        pk=pk,
        role='Staff'
    )

    staff.is_active = not staff.is_active
    staff.save(update_fields=['is_active'])

    if staff.is_active:

        messages.success(
            request,
            f'{staff.get_full_name()} has been reactivated successfully.'
        )

    else:

        messages.success(
            request,
            f'{staff.get_full_name()} has been deactivated successfully.'
        )

    return redirect('staff_list')
