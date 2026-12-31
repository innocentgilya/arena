"""Every admin page opens, and a book can be edited there."""
import tempfile

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from library.models import Book
from userauths import signin


@override_settings(STORAGES={'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
                             'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class AdminPagesTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(email='boss@example.com', username='boss', password='x-pass-12345')
        self.client.force_login(self.user, backend='django.contrib.auth.backends.ModelBackend')

    def test_every_list_and_add_page_opens(self):
        for model in admin.site._registry:
            name = f'admin:{model._meta.app_label}_{model._meta.model_name}'
            with self.subTest(model=model.__name__):
                self.assertEqual(self.client.get(reverse(name + '_changelist')).status_code, 200)
                self.assertIn(self.client.get(reverse(name + '_add')).status_code, (200, 403))

    def test_wrong_passwords_are_limited_here_too(self):
        self.client.logout()
        for _ in range(5):
            res = self.client.post('/admin/login/', {'username': 'boss@example.com', 'password': 'wrong'})
        self.assertContains(res, 'Too many wrong passwords')
        good = {'username': 'boss@example.com', 'password': 'x-pass-12345'}
        self.assertContains(self.client.post('/admin/login/', good), 'Too many wrong passwords')
        signin.clear(self.user)
        self.assertEqual(self.client.post('/admin/login/', good).status_code, 302)

    def test_a_user_and_a_book_can_be_edited(self):
        self.assertEqual(self.client.get(reverse('admin:userauths_user_change', args=[self.user.pk])).status_code, 200)
        book = Book(title='Algebra', author='KLB', grade='9', subject='Maths', published_date=timezone.localdate())
        book.pdf_file = 'book_pdfs/algebra.pdf'
        book.save()
        res = self.client.post(reverse('admin:library_book_change', args=[book.pk]), {
            'title': 'Algebra 2', 'author': 'KLB', 'grade': '9', 'subject': 'Maths', 'published_date': '2026-01-01'})
        self.assertEqual(res.status_code, 302)
        book.refresh_from_db()
        self.assertEqual((book.title, book.pdf_file.name), ('Algebra 2', 'book_pdfs/algebra.pdf'))

    def test_the_admin_opens_with_the_live_sites_static_files(self):
        live = {'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
                'staticfiles': {'BACKEND': 'web.storage.StaticStorage'}}
        with tempfile.TemporaryDirectory() as folder, override_settings(STATIC_ROOT=folder, STORAGES=live):
            call_command('collectstatic', interactive=False, verbosity=0)
            page = self.client.get(reverse('admin:userauths_user_change', args=[self.user.pk]))
            self.assertEqual(page.status_code, 200)
            self.assertRegex(page.content.decode(), r'\.[0-9a-f]{12}\.css')  # still the named-by-content files
            self.assertEqual(self.client.get('/').status_code, 302)
