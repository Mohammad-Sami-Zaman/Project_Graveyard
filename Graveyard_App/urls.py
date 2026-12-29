
from django.urls import path
from . import views


urlpatterns = [

    # =========================================
    # PUBLIC WEBSITE (NO LOGIN NEEDED)
    # =========================================
    path('', views.public_home, name='home'),
    path('graveyard-map/', views.public_graveyard_map, name='public_graveyard_map'),


    # =========================================
    # AUTHENTICATION
    # =========================================
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),


    # =========================================
    # ADMIN DASHBOARD
    # =========================================
    path('dashboard/', views.dashboard_view, name='dashboard'),


    # =========================================
    # STAFF DASHBOARD
    # =========================================
    path('staff/dashboard/', views.staff_dashboard_view, name='staff_dashboard'),


    # =========================================
    # STAFF ACCOUNT MANAGEMENT
    # =========================================
    path('management/staff/create/', views.staff_create, name='staff_create'),
    path('management/staff/', views.staff_list, name='staff_list'),

    path(
        'management/staff/<int:pk>/edit/',
        views.staff_edit,
        name='staff_edit'
    ),

    path(
        'management/staff/<int:pk>/toggle-status/',
        views.staff_toggle_status,
        name='staff_toggle_status'
    ),

    path('management/tasks/', views.admin_task_management, name='admin_task_management'),


    # =========================================
    # STAFF MONTHLY SALARY MANAGEMENT
    # =========================================
    path(
        'management/staff/salaries/',
        views.staff_salary_management,
        name='staff_salary_management'
    ),

    path(
        'management/staff/salaries/<int:pk>/update/',
        views.staff_salary_update,
        name='staff_salary_update'
    ),

    path(
        'management/staff/salary-payments/',
        views.staff_payment_management,
        name='staff_payment_management'
    ),

    path(
        'management/staff/salary-history/',
        views.staff_payment_history,
        name='staff_payment_history'
    ),

    path(
        'staff/my-salary/',
        views.staff_salary_history,
        name='staff_salary_history'
    ),


    # =========================================
    # CUSTOMER DASHBOARD AND PAGES
    # =========================================
    path('customer/dashboard/', views.customer_dashboard_view, name='customer_dashboard'),
    path('customer/graveyard/', views.customer_graveyard_view, name='customer_graveyard'),
    path('customer/search/', views.customer_grave_search, name='customer_grave_search'),
    path('customer/book/', views.booking_create, name='booking_create'),
    path('customer/bookings/', views.my_bookings, name='my_bookings'),
    path('customer/bookings/<int:pk>/cancel/', views.customer_booking_cancel, name='customer_booking_cancel'),
    path('customer/graves/', views.my_graves, name='my_graves'),


    # =========================================
    # CUSTOMER FAMILY GRAVE REQUESTS
    # =========================================
    path('customer/family-graves/request/', views.family_grave_request_create, name='family_grave_request_create'),
    path('customer/family-graves/', views.my_family_grave_requests, name='my_family_grave_requests'),
    path('customer/family-graves/<int:pk>/', views.customer_family_grave_detail, name='customer_family_grave_detail'),
    path('customer/family-graves/<int:pk>/cancel/', views.family_grave_request_cancel, name='family_grave_request_cancel'),


    # =========================================
    # DECEASED PERSON MANAGEMENT
    # =========================================
    path('deceased/', views.deceased_list, name='deceased_list'),
    path('deceased/add/', views.deceased_create, name='deceased_create'),
    path('deceased/<int:pk>/edit/', views.deceased_update, name='deceased_update'),
    path('deceased/<int:pk>/delete/', views.deceased_delete, name='deceased_delete'),


    # =========================================
    # GRAVE MANAGEMENT
    # =========================================
    path('graves/', views.grave_list, name='grave_list'),
    path('graves/add/', views.grave_create, name='grave_create'),
    path('graves/<int:pk>/edit/', views.grave_update, name='grave_update'),
    path('graves/<int:pk>/delete/', views.grave_delete, name='grave_delete'),
    path('graves/<int:pk>/history/', views.grave_history, name='grave_history'),
    path('graves/<int:pk>/timeline/', views.grave_history_timeline, name='grave_history_timeline'),


    # =========================================
    # BURIAL RECORD MANAGEMENT
    # =========================================
    path('burials/', views.burial_list, name='burial_list'),
    path('burials/add/', views.burial_create, name='burial_create'),
    path('burials/<int:pk>/edit/', views.burial_update, name='burial_update'),
    path('burials/<int:pk>/status/', views.burial_status_update, name='burial_status_update'),
    path('burials/<int:pk>/delete/', views.burial_delete, name='burial_delete'),


    # =========================================
    # BURIAL DETAILS, RENEWAL AND HISTORY
    # =========================================
    path('burials/history/', views.burial_history, name='burial_history'),
    path('burials/<int:pk>/', views.burial_detail, name='burial_detail'),
    path('burials/<int:pk>/renew/', views.burial_renew, name='burial_renew'),
    path('burials/<int:pk>/archive/', views.burial_archive, name='burial_archive'),
    path('burials/<int:pk>/payment/', views.payment_create, name='payment_create'),


    # =========================================
    # PAYMENT MANAGEMENT
    # =========================================
    path('payments/', views.payment_list, name='payment_list'),


    # =========================================
    # ADMIN BOOKING MANAGEMENT
    # =========================================
    path('bookings/', views.booking_list, name='booking_list'),
    path('bookings/<int:pk>/', views.booking_detail, name='booking_detail'),
    path('bookings/<int:pk>/approve/', views.booking_approve, name='booking_approve'),
    path('bookings/<int:pk>/reject/', views.booking_reject, name='booking_reject'),
    path('bookings/<int:pk>/cancel/', views.booking_cancel, name='booking_cancel'),
    path('bookings/<int:pk>/document/<str:which>/', views.booking_document, name='booking_document'),
    path('bookings/<int:pk>/delete/', views.booking_delete, name='booking_delete'),


    # =========================================
    # FUTURE GRAVE RESERVATION
    # =========================================
    path('bookings/<int:pk>/complete-reservation/', views.reservation_complete, name='reservation_complete'),


    # =========================================
    # ADMIN FAMILY GRAVE REQUESTS
    # =========================================
    path('management/family-grave-requests/', views.admin_family_grave_requests, name='admin_family_grave_requests'),
    path('management/family-grave-requests/<int:pk>/approve/', views.admin_family_grave_approve, name='admin_family_grave_approve'),
    path('management/family-grave-requests/<int:pk>/reject/', views.admin_family_grave_reject, name='admin_family_grave_reject'),
    path('management/family-grave-requests/<int:pk>/', views.admin_family_grave_detail, name='admin_family_grave_detail'),


    # =========================================
    # QR CODE IDENTIFICATION
    # =========================================
    path('grave/<int:pk>/generate-qr/', views.generate_grave_qr, name='generate_grave_qr'),
    path('grave/qr/<uuid:token>/', views.public_grave_qr_detail, name='public_grave_qr_detail'),


    # =========================================
    # CUSTOMER MAINTENANCE REQUEST
    # =========================================
    path('customer/maintenance/create/', views.maintenance_request_create, name='maintenance_request_create'),
    path('customer/maintenance/my-requests/', views.my_maintenance_requests, name='my_maintenance_requests'),
    path('customer/maintenance/<int:pk>/', views.customer_maintenance_detail, name='customer_maintenance_detail'),


    # =========================================
    # ADMIN MAINTENANCE REQUEST
    # =========================================
    path('management/maintenance/', views.admin_maintenance_list, name='admin_maintenance_list'),
    path('management/maintenance/<int:pk>/', views.admin_maintenance_detail, name='admin_maintenance_detail'),
    path('management/maintenance/<int:pk>/delete/', views.admin_maintenance_delete, name='admin_maintenance_delete'),

]
