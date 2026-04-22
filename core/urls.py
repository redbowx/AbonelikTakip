from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('ekle/', views.subscription_create, name='subscription_create'),
    path('ekle/hazir/<int:has_id>/', views.subscription_create_from_has, name='subscription_create_from_has'),
    path('duzenle/<int:pk>/', views.subscription_update, name='subscription_update'),
    path('sil/<int:pk>/', views.subscription_delete, name='subscription_delete'),
    path('api/rates/', views.exchange_rates_api, name='exchange_rates_api'),
    path('api/notifications/', views.notifications_api, name='notifications_api'),
    path('api/notifications/mark-read/', views.mark_notifications_read, name='mark_notifications_read'),
    path('api/announcements/latest/', views.latest_announcement_api, name='latest_announcement_api'),
    path('api/budget/update/', views.update_budget, name='update_budget'),
    path('api/survey/submit/', views.submit_usage_survey, name='submit_usage_survey'),
    path('api/dashboard/update-layout/', views.update_dashboard_layout, name='update_dashboard_layout'),
    path('duyuru/<int:pk>/', views.announcement_detail, name='announcement_detail'),
    path('duyuru/<int:pk>/okunmadi/', views.announcement_mark_unread, name='announcement_mark_unread'),
    
    # Chat API
    path('api/chat/messages/', views.chat_messages_api, name='chat_messages_api'),
    path('api/chat/send/', views.chat_send_api, name='chat_send_api'),
    path('api/chat/moderate/', views.chat_moderate_api, name='chat_moderate_api'),
    path('api/chat/accept-rules/', views.chat_accept_rules_api, name='chat_accept_rules_api'),
]