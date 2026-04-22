from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register_view, name='register'),
    path('search/', views.user_search, name='user_search'),
    path('profile/', views.profile_view, name='profile'),
    path('friends/', views.friend_list_view, name='friend_list'),
    path('friends/<str:username>/', views.user_friend_list_view, name='user_friend_list'),
    path('settings/', views.settings_view, name='settings'),
    path('friend-request/send/<int:user_id>/', views.send_friend_request, name='send_friend_request'),
    path('friend-request/accept/<int:user_id>/', views.accept_friend_request, name='accept_friend_request'),
    path('friend-request/reject/<int:user_id>/', views.reject_friend_request, name='reject_friend_request'),
    path('friend/remove/<int:user_id>/', views.remove_friend, name='remove_friend'),
    path('friend-requests/api/', views.friend_requests_api, name='friend_requests_api'),
    path('u/<str:username>/', views.user_profile_view, name='user_profile'),
    path('chat/create/<int:user_id>/', views.create_private_chat, name='create_private_chat'),
    
    # Moderasyon
    path('mod/warn/<int:user_id>/', views.warn_user, name='warn_user'),
    path('mod/suspend/<int:user_id>/', views.suspend_user, name='suspend_user'),
    path('mod/ban/<int:user_id>/', views.ban_user, name='ban_user'),
]