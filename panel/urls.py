from django.urls import path
from . import views

urlpatterns = [
    path('', views.panel_dashboard, name='panel_dashboard'),
    path('users/', views.user_list, name='panel_user_list'),
    path('users/<int:pk>/edit/', views.user_edit, name='panel_user_edit'),
    path('users/<int:pk>/delete/', views.user_delete, name='panel_user_delete'),
    path('users/<int:pk>/ban/', views.user_ban, name='panel_user_ban'),
    path('users/<int:pk>/unban/', views.user_unban, name='panel_user_unban'),
    path('users/<int:pk>/suspend/', views.user_suspend, name='panel_user_suspend'),
    path('users/<int:pk>/unsuspend/', views.user_unsuspend, name='panel_user_unsuspend'),
    
    path('settings/', views.system_settings, name='panel_settings'),
    
    path('roles/', views.role_list, name='panel_role_list'),
    path('roles/create/', views.role_create, name='panel_role_create'),
    path('roles/<int:pk>/permissions/', views.role_permissions, name='panel_role_permissions'),
    path('roles/<int:pk>/edit/', views.role_edit, name='panel_role_edit'),
    path('roles/<int:pk>/delete/', views.role_delete, name='panel_role_delete'),
    
    path('has/', views.has_list, name='panel_has_list'),
    path('has/create/', views.has_create_platform, name='panel_has_create_platform'),
    path('has/<int:pk>/packages/', views.has_packages, name='panel_has_packages'),
    path('has/<int:pk>/packages/create/', views.has_create_package, name='panel_has_create_package'),
    path('has/package/<int:pk>/edit/', views.has_edit_package, name='panel_has_edit_package'),
    path('has/package/<int:pk>/delete/', views.has_delete_package, name='panel_has_delete_package'),
    path('has/<int:pk>/delete/', views.has_delete_platform, name='panel_has_delete_platform'),
    path('has/scrape-all/', views.has_scrape_all, name='panel_has_scrape_all'),
    path('has/<int:pk>/scrape/', views.has_scrape_platform, name='panel_has_scrape_platform'),
    path('has/<int:pk>/ai-research/', views.has_ai_research, name='panel_has_ai_research'),

    path('currencies/', views.currency_list, name='panel_currency_list'),
    path('currencies/create/', views.currency_create, name='panel_currency_create'),
    path('currencies/<int:pk>/edit/', views.currency_edit, name='panel_currency_edit'),
    path('currencies/<int:pk>/delete/', views.currency_delete, name='panel_currency_delete'),

    path('announcements/', views.announcement_list, name='panel_announcement_list'),
    path('announcements/create/', views.announcement_create, name='panel_announcement_create'),
    path('announcements/<int:pk>/delete/', views.announcement_delete, name='panel_announcement_delete'),
    
    path('roles/reorder/', views.panel_role_reorder, name='panel_role_reorder'),
    path('logs/', views.system_log_list, name='panel_system_log_list'),
]