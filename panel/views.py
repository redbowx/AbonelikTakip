from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.models import User, Group, Permission
from django.contrib.contenttypes.models import ContentType
from core.models import ReadyPlatform, ReadyPackage, Currency, Notification
from .models import SystemSetting, Announcement, SystemLog
from .forms import UserForm, RoleForm, ReadyPlatformForm, ReadyPackageForm, CurrencyForm, SystemSettingForm, UserSuspendForm, UserBanForm, AnnouncementForm
from .utils import log_event
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
import json
from datetime import timedelta

def is_admin(user):
    return user.is_authenticated and (user.is_superuser or user.has_perm('panel.view_admin_panel'))

from django.core.paginator import Paginator

@user_passes_test(is_admin)
def system_log_list(request):
    if not request.user.has_perm('panel.view_system_logs') and not request.user.is_superuser:
        messages.error(request, "Sistem günlüklerini görme yetkiniz yok!"); return redirect('panel_dashboard')
    per_page = request.GET.get('per_page', 20)
    try:
        per_page = int(per_page)
        if per_page not in [10, 20, 30, 50]: per_page = 20
    except ValueError: per_page = 20
    logs_list = SystemLog.objects.all()
    paginator = Paginator(logs_list, per_page)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'panel/system_log_list.html', {'page_obj': page_obj, 'per_page': per_page})

@user_passes_test(is_admin)
def panel_dashboard(request):
    return render(request, 'panel/dashboard.html', {
        'users_count': User.objects.count(),
        'roles_count': Group.objects.count(),
        'has_count': ReadyPlatform.objects.count(),
        'currencies_count': Currency.objects.count(),
        'announcements_count': Announcement.objects.count()
    })

# --- DUYURU YÖNETİMİ ---
@user_passes_test(is_admin)
def announcement_list(request):
    if not request.user.has_perm('panel.view_announcement') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_dashboard')
    return render(request, 'panel/announcement_list.html', {'announcements': Announcement.objects.all()})

@user_passes_test(is_admin)
def announcement_create(request):
    if not request.user.has_perm('panel.add_announcement') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_announcement_list')
    if request.method == 'POST':
        form = AnnouncementForm(request.POST)
        if form.is_valid():
            ann = form.save(); log_event(f"Yeni duyuru: {ann.title}", user=request.user)
            for u in User.objects.filter(is_active=True):
                Notification.objects.create(user=u, notification_type='ANNOUNCEMENT', title="Duyuru", message=ann.title, related_announcement=ann)
            messages.success(request, "Duyuru yayınlandı."); return redirect('panel_announcement_list')
    else: form = AnnouncementForm()
    return render(request, 'panel/form.html', {'form': form, 'title': 'Yeni Duyuru'})

@user_passes_test(is_admin)
def announcement_delete(request, pk):
    if not request.user.has_perm('panel.delete_announcement') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_announcement_list')
    obj = get_object_or_404(Announcement, pk=pk)
    if request.method == 'POST':
        t = obj.title; obj.delete(); log_event(f"Duyuru silindi: {t}", level='WARNING', user=request.user); return redirect('panel_announcement_list')
    return render(request, 'panel/confirm_delete.html', {'obj_name': obj.title})

# --- KULLANICI YÖNETİMİ ---
@user_passes_test(is_admin)
def user_list(request):
    if not request.user.has_perm('panel.view_user') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_dashboard')
    return render(request, 'panel/user_list.html', {'users': User.objects.all().select_related('profile'), 'now': timezone.now()})

@user_passes_test(is_admin)
def user_ban(request, pk):
    u = get_object_or_404(User, pk=pk)
    if not request.user.has_perm('panel.can_ban_users') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_user_list')
    a_rank = getattr(request.user.groups.first().hierarchy, 'rank', 999) if request.user.groups.exists() else (0 if request.user.is_superuser else 999)
    t_rank = getattr(u.groups.first().hierarchy, 'rank', 999) if u.groups.exists() else (0 if u.is_superuser else 999)
    if u.is_superuser or (not request.user.is_superuser and a_rank >= t_rank):
        messages.error(request, "Yetki engeli!"); return redirect('panel_user_list')
    if request.method == 'POST':
        form = UserBanForm(request.POST)
        if form.is_valid():
            reason = "Sebepsiz" if form.cleaned_data.get('without_reason') else form.cleaned_data.get('reason')
            u.is_active = False; u.save(); log_event(f"Banlandı: {u.username}", level='CRITICAL', user=request.user, detail={'sebep': reason}); return redirect('panel_user_list')
    else: 
        form = UserBanForm()
        if not request.user.has_perm('panel.can_ban_without_reason') and not request.user.is_superuser: del form.fields['without_reason']
    return render(request, 'panel/form.html', {'form': form, 'title': f"{u.username} Banla", 'button_text': 'BANLA'})

@user_passes_test(is_admin)
def user_unban(request, pk):
    u = get_object_or_404(User, pk=pk); u.is_active = True; u.save()
    log_event(f"Ban kaldırıldı: {u.username}", user=request.user); return redirect('panel_user_list')

@user_passes_test(is_admin)
def user_suspend(request, pk):
    u = get_object_or_404(User, pk=pk)
    if not request.user.has_perm('panel.can_suspend_users') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_user_list')
    a_rank = getattr(request.user.groups.first().hierarchy, 'rank', 999) if request.user.groups.exists() else (0 if request.user.is_superuser else 999)
    t_rank = getattr(u.groups.first().hierarchy, 'rank', 999) if u.groups.exists() else (0 if u.is_superuser else 999)
    if u.is_superuser or (not request.user.is_superuser and a_rank >= t_rank):
        messages.error(request, "Yetki engeli!"); return redirect('panel_user_list')
    if request.method == 'POST':
        form = UserSuspendForm(request.POST)
        if form.is_valid():
            days = int(form.cleaned_data['days']); reason = "Sebepsiz" if form.cleaned_data.get('without_reason') else form.cleaned_data.get('reason')
            u.profile.suspended_until = timezone.now() + timedelta(days=days); u.profile.save()
            log_event(f"Uzaklaştırıldı: {u.username}", level='WARNING', user=request.user, detail={'sebep': reason, 'süre': days}); return redirect('panel_user_list')
    else: 
        form = UserSuspendForm()
        if not request.user.has_perm('panel.can_suspend_without_reason') and not request.user.is_superuser: del form.fields['without_reason']
    return render(request, 'panel/form.html', {'form': form, 'title': f"{u.username} Uzaklaştır", 'button_text': 'UZAKLAŞTIR'})

@user_passes_test(is_admin)
def user_unsuspend(request, pk):
    u = get_object_or_404(User, pk=pk); u.profile.suspended_until = None; u.profile.save()
    log_event(f"Uzaklaştırma kaldırıldı: {u.username}", user=request.user); return redirect('panel_user_list')

@user_passes_test(is_admin)
def user_edit(request, pk):
    if not request.user.has_perm('panel.change_user') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_user_list')
    u = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        form = UserForm(request.POST, instance=u)
        if form.is_valid():
            user = form.save(commit=False); form.save_m2m()
            if user.groups.exists(): user.is_staff = True
            user.save(); log_event(f"Kullanıcı güncellendi: {user.username}", user=request.user); return redirect('panel_user_list')
    else: form = UserForm(instance=u)
    return render(request, 'panel/form.html', {'form': form, 'title': 'Kullanıcı Düzenle'})

@user_passes_test(is_admin)
def user_delete(request, pk):
    if not request.user.has_perm('panel.delete_user') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_user_list')
    u = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        n = u.username; u.delete(); log_event(f"Kullanıcı SİLİNDİ: {n}", level='CRITICAL', user=request.user); return redirect('panel_user_list')
    return render(request, 'panel/confirm_delete.html', {'obj_name': u.username})

# --- ROL YÖNETİMİ ---
@user_passes_test(is_admin)
def role_list(request):
    if not request.user.has_perm('auth.view_group') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_dashboard')
    return render(request, 'panel/role_list.html', {'roles': Group.objects.all().select_related('hierarchy').order_by('hierarchy__rank')})

@user_passes_test(is_admin)
def role_create(request):
    if not request.user.has_perm('auth.add_group') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_role_list')
    if request.method == 'POST':
        form = RoleForm(request.POST)
        if form.is_valid():
            r = form.save(); from .models import GroupHierarchy
            GroupHierarchy.objects.get_or_create(group=r, defaults={'rank': Group.objects.count()})
            log_event(f"Rol oluşturuldu: {r.name}", user=request.user); return redirect('panel_role_permissions', pk=r.pk)
    else: form = RoleForm()
    return render(request, 'panel/form.html', {'form': form, 'title': 'Yeni Rol Ekle'})

@user_passes_test(is_admin)
def role_permissions(request, pk):
    if not request.user.has_perm('auth.change_group') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_role_list')
    role = get_object_or_404(Group, pk=pk)
    if request.method == 'POST':
        old_p = set(role.permissions.values_list('codename', flat=True))
        perms = request.POST.getlist('permissions')
        role.permissions.clear(); new_objs = Permission.objects.filter(id__in=perms)
        for p in new_objs: role.permissions.add(p)
        new_p = set(new_objs.values_list('codename', flat=True))
        log_event(f"Rol yetkileri: {role.name}", level='WARNING', user=request.user, detail={'eklenen': list(new_p - old_p), 'çıkarılan': list(old_p - new_p)}); return redirect('panel_role_list')

    content_types = ContentType.objects.filter(model__in=['user', 'group', 'readyplatform', 'readypackage', 'currency', 'announcement', 'profile', 'systemsetting', 'grouphierarchy', 'systemlog'])
    PERM_MAPPING = {
        'view_announcement': {'name': 'Duyuruları Gör', 'desc': 'Liste görme.', 'group': 'Duyuru İzinleri'},
        'add_announcement': {'name': 'Duyuru Yayınla', 'desc': 'Yeni ekleme.', 'group': 'Duyuru İzinleri'},
        'change_announcement': {'name': 'Duyuru Düzenle', 'desc': 'İçerik değiştirme.', 'group': 'Duyuru İzinleri'},
        'delete_announcement': {'name': 'Duyuru Sil', 'desc': 'Silme işlemi.', 'group': 'Duyuru İzinleri'},
        'view_currency': {'name': 'Kurları Gör', 'desc': 'Para birimleri.', 'group': 'Para Birimi İzinleri'},
        'add_currency': {'name': 'Para Birimi Ekle', 'desc': 'Yeni kur.', 'group': 'Para Birimi İzinleri'},
        'change_currency': {'name': 'Para Birimi Düzenle', 'desc': 'Kur ayarları.', 'group': 'Para Birimi İzinleri'},
        'delete_currency': {'name': 'Para Birimi Sil', 'desc': 'Kur silme.', 'group': 'Para Birimi İzinleri'},
        'view_grouphierarchy': {'name': 'Hiyerarşiyi Gör', 'desc': 'Sıralama sayfası.', 'group': 'Hiyerarşi İzinleri'},
        'manage_hierarchy': {'name': 'Hiyerarşiyi Düzenle', 'desc': 'Sürükle-bırak yetkisi.', 'group': 'Hiyerarşi İzinleri'},
        'view_user': {'name': 'Kullanıcı Listesi', 'desc': 'Listeyi görme.', 'group': 'Kullanıcı İzinleri'},
        'add_user': {'name': 'Kullanıcı Ekle', 'desc': 'Yeni hesap.', 'group': 'Kullanıcı İzinleri'},
        'change_user': {'name': 'Kullanıcı Düzenle', 'desc': 'Bilgi değiştirme.', 'group': 'Kullanıcı İzinleri'},
        'delete_user': {'name': 'Kullanıcı Sil', 'desc': 'Hesap silme.', 'group': 'Kullanıcı İzinleri'},
        'can_ban_users': {'name': 'Banlama Yetkisi', 'desc': 'Hesap yasaklama.', 'group': 'Kullanıcı İzinleri'},
        'can_suspend_users': {'name': 'Uzaklaştırma Yetkisi', 'desc': 'Süreli ceza.', 'group': 'Kullanıcı İzinleri'},
        'can_ban_without_reason': {'name': 'Sebepsiz Banlama', 'desc': 'Sebepsiz ban yetkisi.', 'group': 'Kullanıcı İzinleri'},
        'can_suspend_without_reason': {'name': 'Sebepsiz Uzaklaştırma', 'desc': 'Sebepsiz ceza yetkisi.', 'group': 'Kullanıcı İzinleri'},
        'view_readyplatform': {'name': 'Platformları Gör', 'desc': 'HAS listesi.', 'group': 'HAS İzinleri'},
        'add_readyplatform': {'name': 'Platform Ekle', 'desc': 'Yeni HAS platformu.', 'group': 'HAS İzinleri'},
        'view_readypackage': {'name': 'Paketleri Gör', 'desc': 'HAS paketleri.', 'group': 'HAS İzinleri'},
        'add_readypackage': {'name': 'Paket Ekle', 'desc': 'Yeni HAS paketi.', 'group': 'HAS İzinleri'},
        'view_system_logs': {'name': 'Logları Gör', 'desc': 'Sistem günlükleri.', 'group': 'Sistem İzinleri'},
        'view_admin_panel': {'name': 'Paneli Görebilme', 'desc': 'Yönetici giriş yetkisi.', 'group': 'Sistem İzinleri'},
        'can_edit_dashboard': {'name': 'Panoyu Düzenle', 'desc': 'Kart yönetimi.', 'group': 'Sistem İzinleri'},
        'change_systemsetting': {'name': 'Ayarları Düzenle', 'desc': 'Genel ayarlar.', 'group': 'Sistem İzinleri'},
    }
    all_p = []; processed = set()
    for p in Permission.objects.filter(content_type__in=content_types):
        if p.codename in PERM_MAPPING and p.codename not in processed:
            info = PERM_MAPPING[p.codename]; all_p.append({'id': p.id, 'name': info['name'], 'desc': info['desc'], 'group': info['group']}); processed.add(p.codename)
    all_p.sort(key=lambda x: x['group'])
    return render(request, 'panel/role_permissions.html', {'role': role, 'all_perms': all_p, 'role_perms': list(role.permissions.values_list('id', flat=True))})

@user_passes_test(is_admin)
def role_edit(request, pk): return redirect('panel_role_permissions', pk=pk)
@user_passes_test(is_admin)
def role_delete(request, pk):
    r = get_object_or_404(Group, pk=pk); n = r.name; r.delete(); log_event(f"Rol silindi: {n}", user=request.user); return redirect('panel_role_list')

@user_passes_test(is_admin)
def panel_role_reorder(request):
    # Görme Yetkisi Kontrolü
    if not request.user.has_perm('panel.view_grouphierarchy') and not request.user.is_superuser:
        messages.error(request, "Hiyerarşiyi görme yetkiniz yok!"); return redirect('panel_dashboard')

    if request.method == 'POST':
        # Düzenleme Yetkisi Kontrolü
        if not request.user.has_perm('panel.manage_hierarchy') and not request.user.is_superuser:
            return JsonResponse({'status': 'error', 'message': 'Sıralama yetkiniz yok!'}, status=403)
            
        try:
            data = json.loads(request.body)
            from .models import GroupHierarchy
            for i, gid in enumerate(data.get('order', [])): GroupHierarchy.objects.filter(group_id=gid).update(rank=i)
            log_event("Hiyerarşi güncellendi.", user=request.user); return JsonResponse({'status': 'success'})
        except: return JsonResponse({'status': 'error'}, status=400)
    
    return render(request, 'panel/role_reorder.html', {'roles': Group.objects.all().select_related('hierarchy').order_by('hierarchy__rank')})

# --- HAS Platformları ---
@user_passes_test(is_admin)
def has_list(request):
    if not request.user.has_perm('panel.view_readyplatform') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_dashboard')
    return render(request, 'panel/has_list.html', {'platforms': ReadyPlatform.objects.all()})

@user_passes_test(is_admin)
def has_create_platform(request):
    if not request.user.has_perm('panel.add_readyplatform') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_has_list')
    if request.method == 'POST':
        form = ReadyPlatformForm(request.POST)
        if form.is_valid(): p = form.save(); log_event(f"HAS: {p.name}", user=request.user); return redirect('panel_has_list')
    else: form = ReadyPlatformForm()
    return render(request, 'panel/form.html', {'form': form, 'title': 'Yeni Platform'})

@user_passes_test(is_admin)
def has_delete_platform(request, pk):
    if not request.user.has_perm('panel.delete_readyplatform') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_has_list')
    p = get_object_or_404(ReadyPlatform, pk=pk); p.delete(); return redirect('panel_has_list')

@user_passes_test(is_admin)
def has_packages(request, pk):
    if not request.user.has_perm('panel.view_readypackage') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_has_list')
    p = get_object_or_404(ReadyPlatform, pk=pk); return render(request, 'panel/has_packages.html', {'platform': p, 'packages': p.packages.all()})

@user_passes_test(is_admin)
def has_create_package(request, pk):
    if not request.user.has_perm('panel.add_readypackage') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_has_packages', pk=pk)
    p = get_object_or_404(ReadyPlatform, pk=pk)
    if request.method == 'POST':
        form = ReadyPackageForm(request.POST)
        if form.is_valid(): pkg = form.save(commit=False); pkg.platform = p; pkg.save(); return redirect('panel_has_packages', pk=p.pk)
    else: form = ReadyPackageForm()
    return render(request, 'panel/form.html', {'form': form, 'title': 'Yeni Paket'})

@user_passes_test(is_admin)
def has_edit_package(request, pk):
    pkg = get_object_or_404(ReadyPackage, pk=pk)
    if request.method == 'POST':
        form = ReadyPackageForm(request.POST, instance=pkg)
        if form.is_valid(): form.save(); return redirect('panel_has_packages', pk=pkg.platform.pk)
    else: form = ReadyPackageForm(instance=pkg)
    return render(request, 'panel/form.html', {'form': form, 'title': 'Düzenle'})

@user_passes_test(is_admin)
def has_delete_package(request, pk):
    pkg = get_object_or_404(ReadyPackage, pk=pk); p_pk = pkg.platform.pk; pkg.delete(); return redirect('panel_has_packages', pk=p_pk)

@user_passes_test(is_admin)
def has_scrape_all(request):
    from core.tasks import update_platform_prices
    for p in ReadyPlatform.objects.filter(scraping_enabled=True):
        try: update_platform_prices(p.id)
        except: pass
    messages.success(request, "Tüm fiyatlar güncellendi."); return redirect('panel_has_list')

@user_passes_test(is_admin)
def has_scrape_platform(request, pk):
    from core.tasks import update_platform_prices
    try: update_platform_prices(pk)
    except: pass
    return redirect('panel_has_packages', pk=pk)

@user_passes_test(is_admin)
def has_ai_research(request, pk):
    from core.services.price_scraper import GoogleAIScraper
    p = get_object_or_404(ReadyPlatform, pk=pk)
    try:
        res = GoogleAIScraper().research_platform(p.name); tl = Currency.objects.get(code='TL')
        for i in res: ReadyPackage.objects.get_or_create(platform=p, name=i['name'], defaults={'amount': i['price'], 'currency': tl, 'billing_period': i['period']})
    except: pass
    return redirect('panel_has_packages', pk=pk)

# --- Para Birimi ---
@user_passes_test(is_admin)
def currency_list(request):
    if not request.user.has_perm('panel.view_currency') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_dashboard')
    return render(request, 'panel/currency_list.html', {'currencies': Currency.objects.all()})

@user_passes_test(is_admin)
def currency_create(request):
    if not request.user.has_perm('panel.add_currency') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_currency_list')
    if request.method == 'POST':
        form = CurrencyForm(request.POST)
        if form.is_valid(): c = form.save(); log_event(f"Kur: {c.code}", user=request.user); return redirect('panel_currency_list')
    else: form = CurrencyForm()
    return render(request, 'panel/form.html', {'form': form, 'title': 'Yeni Kur'})

@user_passes_test(is_admin)
def currency_edit(request, pk):
    if not request.user.has_perm('panel.change_currency') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_currency_list')
    c = get_object_or_404(Currency, pk=pk)
    if request.method == 'POST':
        form = CurrencyForm(request.POST, instance=c)
        if form.is_valid(): form.save(); return redirect('panel_currency_list')
    else: form = CurrencyForm(instance=c)
    return render(request, 'panel/form.html', {'form': form, 'title': 'Düzenle'})

@user_passes_test(is_admin)
def currency_delete(request, pk):
    if not request.user.has_perm('panel.delete_currency') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_currency_list')
    c = get_object_or_404(Currency, pk=pk); c.delete(); return redirect('panel_currency_list')

# --- Ayarlar ---
@user_passes_test(is_admin)
def system_settings(request):
    if not request.user.has_perm('panel.change_systemsetting') and not request.user.is_superuser:
        messages.error(request, "Yetkiniz yok!"); return redirect('panel_dashboard')
    obj = SystemSetting.objects.first()
    if request.method == 'POST':
        form = SystemSettingForm(request.POST, instance=obj)
        if form.is_valid(): form.save(); log_event("Ayarlar güncellendi.", user=request.user); return redirect('panel_dashboard')
    else: form = SystemSettingForm(instance=obj)
    return render(request, 'panel/form.html', {'form': form, 'title': 'Sistem Ayarları'})
