from django.urls import path

from . import api_views

app_name = 'auth_api'
urlpatterns = [
    path('register/', api_views.RegisterAPIView.as_view(), name='register'),
    path('login/', api_views.LoginAPIView.as_view(), name='login'),
    path('logout/', api_views.LogoutAPIView.as_view(), name='logout'),
    path('me/', api_views.MeAPIView.as_view(), name='me'),
    path('profile/', api_views.ProfileAPIView.as_view(), name='profile'),
    path('delete-account/', api_views.DeleteAccountAPIView.as_view(), name='delete_account'),
    path('users/', api_views.UserListAPIView.as_view(), name='user_list'),
    path('users/<str:username>/', api_views.UserDetailAPIView.as_view(), name='user_detail'),
]
