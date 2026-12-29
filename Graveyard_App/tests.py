from datetime import date

from django.test import TestCase
from django.urls import reverse

from .models import (
    CustomUser,
    DeceasedPerson,
    Grave,
    BurialRecord,
)


class PublicWebsiteTests(TestCase):

    def setUp(self):

        self.free_grave = Grave.objects.create(
            grave_id='GR-T01', section='T', row='1', column='1'
        )

        self.used_grave = Grave.objects.create(
            grave_id='GR-T02', section='T', row='1', column='2',
            status='Occupied', notes='Internal note'
        )

        person = DeceasedPerson.objects.create(
            full_name='Secret Person Name',
            death_date=date(2026, 1, 1),
        )

        BurialRecord.objects.create(
            deceased_person=person,
            grave=self.used_grave,
            burial_date=date(2026, 1, 3),
            period_years=5,
            end_date=date(2031, 1, 3),
            status='Active',
        )

        self.customer = CustomUser.objects.create_user(
            username='customer1', password='pass12345', role='Customer'
        )

    def test_home_page_is_public(self):

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Our Services')

    def test_public_map_hides_private_details(self):

        response = self.client.get(reverse('public_graveyard_map'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'GR-T01')
        self.assertContains(response, 'data-status="Occupied"')
        self.assertContains(response, 'data-period="5"')
        self.assertNotContains(response, 'Secret Person Name')
        self.assertNotContains(response, 'Internal note')

    def test_service_asks_for_login_then_returns(self):

        url = reverse('booking_create') + '?grave=1'

        response = self.client.get(url)

        self.assertRedirects(
            response,
            reverse('login') + '?next=/customer/book/%3Fgrave%3D1',
            fetch_redirect_response=False,
        )

        response = self.client.post(reverse('login'), {
            'username': 'customer1',
            'password': 'pass12345',
            'next': url,
        })

        self.assertRedirects(response, url, fetch_redirect_response=False)

    def test_login_ignores_outside_links(self):

        response = self.client.post(reverse('login'), {
            'username': 'customer1',
            'password': 'pass12345',
            'next': 'https://example.com/',
        })

        self.assertRedirects(
            response,
            reverse('customer_dashboard'),
            fetch_redirect_response=False,
        )

    def test_logout_returns_to_home(self):

        self.client.force_login(self.customer)

        response = self.client.post(reverse('logout'))

        self.assertRedirects(
            response, reverse('home'), fetch_redirect_response=False
        )


import shutil
import tempfile
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from .models import Booking


TEST_MEDIA_ROOT = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class BookingDocumentTests(TestCase):

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):

        self.grave = Grave.objects.create(
            grave_id='GR-D01', section='D', row='1', column='1'
        )

        self.customer = CustomUser.objects.create_user(
            username='doc_customer', password='pass12345', role='Customer'
        )

        self.other = CustomUser.objects.create_user(
            username='doc_other', password='pass12345', role='Customer'
        )

        self.admin = CustomUser.objects.create_user(
            username='doc_admin', password='pass12345', role='Admin'
        )

    def booking_data(self, **extra):

        today = date.today()

        data = {
            'grave': self.grave.pk,
            'reservation_type': 'Regular',
            'deceased_name': 'Test Person',
            'death_date': (today - timedelta(days=1)).isoformat(),
            'burial_date': (today + timedelta(days=1)).isoformat(),
            'period_option': '1',
            'period_years': '1',
            'phone': '01700000000',
            'document_type': 'NID',
        }

        data.update(extra)

        return data

    def test_booking_needs_a_document(self):

        self.client.force_login(self.customer)

        response = self.client.post(
            reverse('booking_create'), self.booking_data()
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Booking.objects.count(), 0)
        self.assertTrue(response.context['form'].errors.get('document'))

    def test_booking_with_document_is_saved_and_private(self):

        self.client.force_login(self.customer)

        upload = SimpleUploadedFile(
            'nid.pdf', b'%PDF-1.4 test', content_type='application/pdf'
        )

        response = self.client.post(
            reverse('booking_create'),
            self.booking_data(document=upload),
        )

        self.assertRedirects(
            response, reverse('my_bookings'), fetch_redirect_response=False
        )

        booking = Booking.objects.get()

        self.assertTrue(booking.document.name.startswith('booking_documents/'))
        self.assertNotIn('nid', booking.document.name)

        url = reverse('booking_document', args=[booking.pk, 'main'])

        # The customer who sent it can open it.
        self.assertEqual(self.client.get(url).status_code, 200)

        # Another customer cannot.
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)

        # The admin can, and sees the link on the booking page.
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(url).status_code, 200)

        detail = self.client.get(reverse('booking_detail', args=[booking.pk]))
        self.assertContains(detail, url)

    def test_wrong_file_type_is_rejected(self):

        self.client.force_login(self.customer)

        upload = SimpleUploadedFile(
            'nid.exe', b'MZ', content_type='application/octet-stream'
        )

        response = self.client.post(
            reverse('booking_create'),
            self.booking_data(document=upload),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Booking.objects.count(), 0)

    def test_large_file_is_rejected(self):

        self.client.force_login(self.customer)

        upload = SimpleUploadedFile(
            'nid.pdf', b'0' * (5 * 1024 * 1024 + 1),
            content_type='application/pdf'
        )

        response = self.client.post(
            reverse('booking_create'),
            self.booking_data(document=upload),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('5 MB', str(response.context['form'].errors))
