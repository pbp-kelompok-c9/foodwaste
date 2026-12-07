"""Endpoint Django REST Framework modul User & Authentication untuk aplikasi mobile.

Autentikasi memakai token: klien mengirim `Authorization: Token <key>` setelah login.
"""

from django.contrib.auth import logout
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models.deletion import ProtectedError
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import Profile
from .profile_views import PAGE_SIZE, _own_profile, _public_profile
from .serializers import (
    AccountSerializer, DeleteAccountSerializer, LoginSerializer, ProfileUpdateSerializer,
    RegisterSerializer,
)


class RegisterAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {'message': 'Akun berhasil dibuat. Silakan login.', 'username': user.username},
            status=status.HTTP_201_CREATED,
        )


class LoginAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        token, _ = Token.objects.get_or_create(user=user)
        return Response({
            'message': f'Selamat datang, {user.username}!',
            'token': token.key,
            'user': AccountSerializer(user).data,
        })


class LogoutAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        logout(request)
        return Response({'message': 'Berhasil logout.'})


class MeAPIView(APIView):
    """Akun yang sedang login; dipakai aplikasi untuk memulihkan sesi dari token."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({'user': AccountSerializer(request.user).data})


class ProfileAPIView(APIView):
    """Profil sendiri: GET untuk melihat (termasuk kontak), PATCH untuk mengubah."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({'profile': _own_profile(request.user).to_dict(include_contact=True)})

    def patch(self, request):
        serializer = ProfileUpdateSerializer(_own_profile(request.user), data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = serializer.save()
        return Response({
            'message': 'Profil berhasil diperbarui.',
            'profile': profile.to_dict(include_contact=True),
        })


class DeleteAccountAPIView(APIView):
    """Hapus akun sendiri; wajib mengetik ulang username (`confirm_username`)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = DeleteAccountSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                request.user.delete()
        except ProtectedError:
            return Response(
                {'non_field_errors': ['Akun tidak bisa dihapus karena masih memiliki acara. '
                                      'Hapus acaramu terlebih dahulu.']},
                status=status.HTTP_400_BAD_REQUEST,
            )
        logout(request)
        return Response({'message': 'Akun berhasil dihapus.'})


class UserListAPIView(APIView):
    """Direktori pengguna aktif. Filter: `q` (nama/username), `kota`; 12 per halaman.

    Nomor HP dan ID LINE hanya disertakan untuk pengguna yang sudah login.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        query = request.query_params.get('q', '').strip()[:100]
        city = request.query_params.get('kota', '').strip()[:60]
        active = Profile.objects.select_related('user').filter(user__is_active=True)
        page = Paginator(active.search(query, city), PAGE_SIZE).get_page(
            request.query_params.get('page'))
        show_contact = request.user.is_authenticated
        return Response({
            'results': [p.to_dict(include_contact=show_contact) for p in page.object_list],
            'page': page.number,
            'num_pages': page.paginator.num_pages,
            'count': page.paginator.count,
            'cities': list(active.cities()),
        })


class UserDetailAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, username):
        profile = _public_profile(username)
        return Response({
            'profile': profile.to_dict(include_contact=request.user.is_authenticated)})
