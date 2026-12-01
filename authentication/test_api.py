from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from event_management.models import Event

from .models import Profile

User = get_user_model()
PASSWORD = 'FoodWaste!47-StrongPassword'


class AuthAPITests(APITestCase):
    def setUp(self):
        cache.clear()  # reset throttle antar test

    def create_user(self, username='peserta', **kwargs):
        return User.objects.create_user(username, f'{username}@example.com', PASSWORD, **kwargs)

    def test_register_creates_plain_user(self):
        response = self.client.post(reverse('auth_api:register'), {
            'username': 'baru', 'email': 'baru@example.com',
            'password1': PASSWORD, 'password2': PASSWORD,
            'is_staff': True, 'is_superuser': True,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username='baru')
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(user.is_staff or user.is_superuser)

    def test_register_rejects_invalid_data(self):
        self.create_user('ada')
        cases = [
            {'password2': 'beda-password-123'},
            {'password1': '123', 'password2': '123'},
            {'email': 'bukan-email'},
            {'username': 'ada'},
        ]
        for changes in cases:
            with self.subTest(changes=changes):
                data = {'username': 'baru', 'email': 'baru@example.com',
                        'password1': PASSWORD, 'password2': PASSWORD, **changes}
                response = self.client.post(reverse('auth_api:register'), data, format='json')
                self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username='baru').exists())

    def test_login_returns_token_and_roles(self):
        user = self.create_user()
        user.groups.add(Group.objects.get_or_create(name='EO')[0])
        response = self.client.post(reverse('auth_api:login'),
                                    {'username': 'peserta', 'password': PASSWORD}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['token'], Token.objects.get(user=user).key)
        self.assertTrue(response.data['user']['is_eo'])
        self.assertFalse(response.data['user']['is_admin'])

    def test_login_wrong_password_or_inactive(self):
        self.create_user()
        self.create_user('nonaktif', is_active=False)
        for username, password in [('peserta', 'salah'), ('nonaktif', PASSWORD)]:
            response = self.client.post(reverse('auth_api:login'),
                                        {'username': username, 'password': password}, format='json')
            self.assertEqual(response.status_code, 400)
        self.assertFalse(Token.objects.exists())

    def test_me_and_logout_with_token(self):
        self.assertEqual(self.client.get(reverse('auth_api:me')).status_code, 401)
        token = Token.objects.create(user=self.create_user())
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.assertEqual(self.client.get(reverse('auth_api:me')).data['user']['username'], 'peserta')
        self.assertEqual(self.client.post(reverse('auth_api:logout')).status_code, 200)
        self.assertFalse(Token.objects.exists())
        self.assertEqual(self.client.get(reverse('auth_api:me')).status_code, 401)


class ProfileAPITests(APITestCase):
    """Profil, hapus akun, dan direktori pengguna untuk aplikasi mobile."""

    def create_user(self, username='peserta', **profile):
        user = User.objects.create_user(username, f'{username}@example.com', PASSWORD)
        if profile:
            Profile.objects.filter(user=user).update(**profile)
        return user

    def login(self, username='peserta', **profile):
        user = self.create_user(username, **profile)
        token = Token.objects.create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        return user

    def test_own_endpoints_require_token(self):
        self.assertEqual(self.client.get(reverse('auth_api:profile')).status_code, 401)
        self.assertEqual(self.client.patch(reverse('auth_api:profile'), {}).status_code, 401)
        self.assertEqual(self.client.post(reverse('auth_api:delete_account')).status_code, 401)

    def test_get_profile_includes_contact(self):
        self.login(display_name='Peserta Baik', phone='081234567890')
        data = self.client.get(reverse('auth_api:profile')).data['profile']
        self.assertEqual(data['name'], 'Peserta Baik')
        self.assertEqual(data['phone'], '081234567890')

    def test_patch_updates_only_sent_fields(self):
        user = self.login(bio='Bio lama', phone='081234567890')
        response = self.client.patch(reverse('auth_api:profile'),
                                     {'city': '  kota   depok ', 'username': 'diganti'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['profile']['city'], 'Kota Depok')
        profile = Profile.objects.get(user=user)
        self.assertEqual((profile.city, profile.bio, profile.phone),
                         ('Kota Depok', 'Bio lama', '081234567890'))
        user.refresh_from_db()
        self.assertEqual(user.username, 'peserta')

    def test_patch_rejects_invalid_phone(self):
        user = self.login()
        response = self.client.patch(reverse('auth_api:profile'), {'phone': 'abc'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('phone', response.data)
        self.assertEqual(Profile.objects.get(user=user).phone, '')
        response = self.client.patch(reverse('auth_api:profile'), ['bukan', 'objek'], format='json')
        self.assertEqual(response.status_code, 400)

    def test_delete_account_requires_matching_username(self):
        user = self.login()
        response = self.client.post(reverse('auth_api:delete_account'),
                                    {'confirm_username': 'salah'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('confirm_username', response.data)
        response = self.client.post(reverse('auth_api:delete_account'),
                                    {'confirm_username': 'peserta'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(pk=user.pk).exists())
        self.assertFalse(Token.objects.exists())

    def test_delete_account_blocked_for_admin_and_event_owner(self):
        admin = User.objects.create_superuser('admin', 'admin@example.com', PASSWORD)
        self.client.force_authenticate(admin)
        response = self.client.post(reverse('auth_api:delete_account'),
                                    {'confirm_username': 'admin'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('non_field_errors', response.data)

        owner = self.create_user('eo')
        Event.objects.create(name='Festival', event_date=timezone.now(), description='Acara',
                             location='Depok', created_by=owner)
        self.client.force_authenticate(owner)
        response = self.client.post(reverse('auth_api:delete_account'),
                                    {'confirm_username': 'eo'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('masih memiliki acara', response.data['non_field_errors'][0])
        self.assertTrue(User.objects.filter(username__in=['admin', 'eo']).count() == 2)

    def test_directory_hides_contact_for_guests(self):
        self.create_user('andi', city='Depok', phone='081234567890')
        self.create_user('budi', city='Jakarta')
        User.objects.create_user('nonaktif', is_active=False)
        data = self.client.get(reverse('auth_api:user_list')).data
        self.assertEqual(data['count'], 2)
        self.assertEqual(data['cities'], ['Depok', 'Jakarta'])
        self.assertNotIn('phone', data['results'][0])

        self.login()
        data = self.client.get(reverse('auth_api:user_list'), {'kota': 'depok'}).data
        self.assertEqual([p['username'] for p in data['results']], ['andi'])
        self.assertEqual(data['results'][0]['phone'], '081234567890')

    def test_directory_search_and_pagination(self):
        for i in range(13):
            self.create_user(f'user{i:02d}')
        self.create_user('lain', display_name='Sari')
        self.assertEqual(self.client.get(reverse('auth_api:user_list'), {'q': 'sari'}).data['count'], 1)
        page2 = self.client.get(reverse('auth_api:user_list'), {'q': 'user', 'page': 2}).data
        self.assertEqual((page2['page'], page2['num_pages'], len(page2['results'])), (2, 2, 1))

    def test_user_detail(self):
        self.create_user('andi', line_id='andi_line')
        url = reverse('auth_api:user_detail', args=['andi'])
        self.assertNotIn('line_id', self.client.get(url).data['profile'])
        self.login()
        self.assertEqual(self.client.get(url).data['profile']['line_id'], 'andi_line')
        self.assertEqual(
            self.client.get(reverse('auth_api:user_detail', args=['tidak-ada'])).status_code, 404)
