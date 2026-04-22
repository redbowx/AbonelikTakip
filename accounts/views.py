from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .forms import CustomUserCreationForm

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            auth_login(request, form.get_user())
            messages.success(request, "Başarıyla giriş yaptınız.")
            return redirect('dashboard')
        else:
            messages.error(request, "Geçersiz kullanıcı adı veya şifre.")
    else:
        form = AuthenticationForm()
    return render(request, 'accounts/login.html', {'form': form})

@login_required
def logout_view(request):
    # Online durumunu hemen kapat
    try:
        profile = request.user.profile
        profile.last_activity = None
        profile.save()
    except:
        pass
    
    # Session verisini de temizle (middleware için)
    if 'last_activity_update' in request.session:
        del request.session['last_activity_update']
        
    auth_logout(request)
    messages.success(request, "Başarıyla çıkış yaptınız.")
    return redirect('login')
from django.contrib.auth.models import User
from .models import Friendship, Profile
from django.db.models import Q
from .forms import ProfileUpdateForm, CustomUserCreationForm

@login_required
def user_search(request):
    query = request.GET.get('q', '')
    users = []
    if query:
        users = User.objects.filter(
            Q(username__icontains=query) | Q(first_name__icontains=query) | Q(last_name__icontains=query)
        ).exclude(id=request.user.id).select_related('profile')
        
        for user in users:
            friendship = Friendship.objects.filter(
                (Q(sender=request.user) & Q(receiver=user)) |
                (Q(sender=user) & Q(receiver=request.user))
            ).first()
            user.friendship_status = friendship.status if friendship else 'NONE'
            user.is_sender = friendship.sender == request.user if friendship else False

    return render(request, 'user_search.html', {'users': users, 'query': query})

@login_required
def profile_view(request):
    profile = request.user.profile
    
    # Kendi istatistiklerini hesapla
    friends_count = Friendship.objects.filter(
        (Q(sender=request.user) | Q(receiver=request.user)),
        status='ACCEPTED'
    ).count()

    from core.models import Subscription
    subscriptions = Subscription.objects.filter(user=request.user)
    
    total_monthly = 0
    for s in subscriptions:
        val = float(s.amount)
        if s.billing_period == 'yearly':
            val = val / 12
        elif s.billing_period == 'weekly':
            val = val * 4
        total_monthly += val

    return render(request, 'user_profile.html', {
        'target_user': request.user,
        'friends_count': friends_count,
        'subscriptions': subscriptions,
        'total_monthly': total_monthly,
        'is_owner': True,
        'show_subscriptions': True,
        'is_friend': False # Kendi profilimiz olduğu için arkadaşlık durumu kontrolüne gerek yok
    })

@login_required
def friend_list_view(request):
    friendships = Friendship.objects.filter(
        (Q(sender=request.user) | Q(receiver=request.user)),
        status='ACCEPTED'
    ).select_related('sender', 'receiver')
    
    friends = []
    for f in friendships:
        if f.sender == request.user:
            friends.append(f.receiver)
        else:
            friends.append(f.sender)
            
    return render(request, 'accounts/friend_list.html', {'friends': friends})

@login_required
def settings_view(request):
    profile = request.user.profile
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Ayarlarınız başarıyla güncellendi.")
            return redirect('profile')
    else:
        form = ProfileUpdateForm(instance=profile)
    
    return render(request, 'accounts/settings.html', {'form': form})

@login_required
def send_friend_request(request, user_id):
    receiver = get_object_or_404(User, id=user_id)
    if receiver == request.user:
        messages.error(request, "Kendinize arkadaşlık isteği gönderemezsiniz.")
        return redirect('user_search')
    
    Friendship.objects.get_or_create(sender=request.user, receiver=receiver)
    messages.success(request, f"{receiver.username} kullanıcısına istek gönderildi.")
    return redirect(request.META.get('HTTP_REFERER', 'user_search'))

@login_required
def accept_friend_request(request, user_id):
    sender = get_object_or_404(User, id=user_id)
    friendship = get_object_or_404(Friendship, sender=sender, receiver=request.user)
    friendship.status = 'ACCEPTED'
    friendship.save()
    messages.success(request, f"{sender.username} ile artık arkadaşsınız!")
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))

@login_required
def reject_friend_request(request, user_id):
    sender = get_object_or_404(User, id=user_id)
    Friendship.objects.filter(sender=sender, receiver=request.user).delete()
    messages.info(request, "Arkadaşlık isteği reddedildi.")
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))

@login_required
def remove_friend(request, user_id):
    target_user = get_object_or_404(User, id=user_id)
    Friendship.objects.filter(
        (Q(sender=request.user) & Q(receiver=target_user)) |
        (Q(sender=target_user) & Q(receiver=request.user))
    ).delete()
    messages.info(request, f"{target_user.username} arkadaş listenizden çıkarıldı.")
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))

@login_required
def create_private_chat(request, user_id):
    target_user = get_object_or_404(User, id=user_id)
    # Arkadaşlık kontrolü
    is_friend = Friendship.objects.filter(
        (Q(sender=request.user) & Q(receiver=target_user)) |
        (Q(sender=target_user) & Q(receiver=request.user)),
        status='ACCEPTED'
    ).exists()
    
    if not is_friend:
        messages.error(request, "Sadece arkadaşlarınızla özel sohbet başlatabilirsiniz.")
        return redirect('user_profile', username=target_user.username)
    
    from core.models import ChatRoom
    # İki kullanıcıyı da içeren bir oda var mı bak (global olmayan)
    room = ChatRoom.objects.filter(is_global=False, participants=request.user).filter(participants=target_user).first()
    
    if not room:
        room = ChatRoom.objects.create(name=f"{request.user.username} & {target_user.username}", is_global=False)
        room.participants.add(request.user, target_user)

    # AJAX isteği ise JSON dön, değilse yönlendir
    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.GET.get('format') == 'json':
        return JsonResponse({'room_id': room.id})

    # Dashboard'a odayı seçili gönderelim (session üzerinden veya URL parametresiyle)
    return redirect(f"/?room={room.id}")
@login_required
def user_profile_view(request, username):
    target_user = get_object_or_404(User, username=username)
    if target_user == request.user:
        return redirect('profile')
    
    # Arkadaşlık durumunu kontrol et
    friendship = Friendship.objects.filter(
        (Q(sender=request.user) & Q(receiver=target_user)) |
        (Q(sender=target_user) & Q(receiver=request.user))
    ).first()
    
    is_friend = (friendship.status == 'ACCEPTED') if (friendship and friendship.status) else False
    
    # Hedef kullanıcının arkadaş sayısını hesapla
    friends_count = Friendship.objects.filter(
        (Q(sender=target_user) | Q(receiver=target_user)),
        status='ACCEPTED'
    ).count()

    # İstatistik ve Arkadaş Listesi görünürlüğü kontrolü
    profile = target_user.profile
    show_stats = False
    if profile.stats_visibility == 'PUBLIC':
        show_stats = True
    elif profile.stats_visibility == 'FRIENDS' and is_friend:
        show_stats = True
    
    can_see_friends = is_friend and profile.show_friend_list

    # Abonelikleri gösterelim mi? (Arkadaşsa ve izin vermişse)
    show_subscriptions = is_friend and profile.share_subscriptions
    subscriptions = []
    total_monthly = 0
    if show_subscriptions or show_stats:
        from core.models import Subscription
        subscriptions = Subscription.objects.filter(user=target_user)
        for s in subscriptions:
            val = float(s.amount)
            if s.billing_period == 'yearly':
                val = val / 12
            elif s.billing_period == 'weekly':
                val = val * 4
            total_monthly += val

    # Moderasyon Verileri
    warnings = []
    total_warning_points = 0
    if request.user.has_perm('accounts.warn_users') or request.user.is_superuser:
        warnings = target_user.warnings.all()
        total_warning_points = sum(w.points for w in warnings)

    return render(request, 'user_profile.html', {
        'target_user': target_user,
        'is_friend': is_friend,
        'friendship': friendship,
        'show_subscriptions': show_subscriptions,
        'show_stats': show_stats,
        'can_see_friends': can_see_friends,
        'subscriptions': subscriptions,
        'friends_count': friends_count,
        'total_monthly': total_monthly,
        'is_owner': False,
        'warnings': warnings,
        'total_warning_points': total_warning_points,
    })

from django.utils import timezone
from datetime import timedelta
from .models import UserWarning

@login_required
def warn_user(request, user_id):
    if not (request.user.has_perm('accounts.warn_users') or request.user.is_superuser):
        messages.error(request, "Yetkiniz yok.")
        return redirect('dashboard')
    
    target_user = get_object_or_404(User, id=user_id)
    if request.method == 'POST':
        reason = request.POST.get('reason')
        points = int(request.POST.get('points', 1))
        if points < 1 or points > 3:
            points = 1
        UserWarning.objects.create(user=target_user, moderator=request.user, reason=reason, points=points)
        messages.success(request, f"{target_user.username} adlı kullanıcıya {points} puanlık uyarı eklendi.")
    return redirect('user_profile', username=target_user.username)

@login_required
def suspend_user(request, user_id):
    if not (request.user.has_perm('accounts.warn_users') or request.user.is_superuser):
        messages.error(request, "Yetkiniz yok.")
        return redirect('dashboard')
    
    target_user = get_object_or_404(User, id=user_id)
    if request.method == 'POST':
        hours = int(request.POST.get('hours', 24))
        target_user.profile.suspended_until = timezone.now() + timedelta(hours=hours)
        target_user.profile.save()
        messages.warning(request, f"{target_user.username} adlı kullanıcı {hours} saat süreyle siteden uzaklaştırıldı.")
    return redirect('user_profile', username=target_user.username)

@login_required
def ban_user(request, user_id):
    if not (request.user.has_perm('accounts.warn_users') or request.user.is_superuser):
        messages.error(request, "Yetkiniz yok.")
        return redirect('dashboard')
    
    target_user = get_object_or_404(User, id=user_id)
    if request.method == 'POST':
        # Sınırsız uzaklaştırma için örneğin 10 yıl sonrasına tarih atalım
        target_user.profile.suspended_until = timezone.now() + timedelta(days=3650)
        target_user.profile.save()
        messages.error(request, f"{target_user.username} adlı kullanıcı süresiz olarak banlandı.")
    return redirect('user_profile', username=target_user.username)

@login_required
def user_friend_list_view(request, username):
    target_user = get_object_or_404(User, username=username)
    if target_user == request.user:
        return redirect('friend_list')
    
    # Arkadaşlık durumunu kontrol et
    friendship = Friendship.objects.filter(
        (Q(sender=request.user) & Q(receiver=target_user)) |
        (Q(sender=target_user) & Q(receiver=request.user)),
        status='ACCEPTED'
    ).first()
    
    is_friend = bool(friendship)
    
    if not is_friend or not target_user.profile.show_friend_list:
        messages.error(request, "Bu kullanıcının arkadaş listesini görme yetkiniz yok.")
        return redirect('user_profile', username=username)
    
    friendships = Friendship.objects.filter(
        (Q(sender=target_user) | Q(receiver=target_user)),
        status='ACCEPTED'
    ).select_related('sender', 'receiver')
    
    friends = []
    for f in friendships:
        if f.sender == target_user:
            friends.append(f.receiver)
        else:
            friends.append(f.sender)
            
    return render(request, 'accounts/friend_list.html', {
        'friends': friends, 
        'target_user': target_user,
        'is_other_user': True
    })

@login_required
def friend_requests_api(request):
    api_type = request.GET.get('type', 'requests')
    
    if api_type == 'friends':
        friendships = Friendship.objects.filter(
            (Q(sender=request.user) | Q(receiver=request.user)),
            status='ACCEPTED'
        ).select_related('sender', 'receiver', 'sender__profile', 'receiver__profile')
        
        friends_data = []
        for f in friendships:
            friend = f.receiver if f.sender == request.user else f.sender
            friends_data.append({
                'id': friend.id,
                'username': friend.username,
                'picture': friend.profile.profile_picture.url if friend.profile.profile_picture else None,
                'is_online': friend.profile.is_online()
            })
        return JsonResponse({'friends': friends_data})

    requests = Friendship.objects.filter(receiver=request.user, status='PENDING').select_related('sender')
    data = []
    for r in requests:
        data.append({
            'id': r.id,
            'sender_id': r.sender.id,
            'sender_username': r.sender.username,
            'created_at': r.created_at.strftime('%d.%m.%Y %H:%M')
        })
    return JsonResponse(data, safe=False)

def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Standart rol varsa ata
            from panel.models import SystemSetting
            setting = SystemSetting.objects.first()
            if setting and setting.default_role:
                user.groups.add(setting.default_role)

            auth_login(request, user)
            messages.success(request, "Hesabınız oluşturuldu ve giriş yapıldı.")
            return redirect('dashboard')
        else:
            messages.error(request, "Lütfen formu kontrol edip tekrar deneyin.")
    else:
        form = CustomUserCreationForm()
    return render(request, 'accounts/register.html', {'form': form})