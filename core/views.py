from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import JsonResponse
from django.utils.timezone import now
from django.db.models import Q, Count, Sum
from .models import Subscription, ReadyPlatform, ReadyPackage, Currency, Notification, ChatRoom, ChatMessage
from .forms import SubscriptionForm
from accounts.models import Profile, Friendship
from accounts.forms import BudgetUpdateForm
from panel.models import SystemSetting, Announcement
from django.utils.html import escape
from datetime import date, timedelta
import json
import urllib.request
import random

def get_exchange_rates():
    """Kurları veritabanından çeker (Arka planda Celery ile güncellenir)."""
    rates = {}
    currencies = Currency.objects.all()
    # TRY bazlı oranları oluştur (1 TRY = X Foreign)
    # Veritabanında 1 Foreign = X TRY tutuluyor (Örn: 1 USD = 34 TL)
    for curr in currencies:
        if curr.rate > 0:
            rates[curr.code] = float(1 / curr.rate)
    rates['TRY'] = 1.0
    rates['TL'] = 1.0
    return rates

def exchange_rates_api(request):
    rates = get_exchange_rates()
    return JsonResponse(rates)

def notifications_api(request):
    if not request.user.is_authenticated:
        return JsonResponse([], safe=False)
    notifs = request.user.notifications.all()[:20]
    data = []
    for n in notifs:
        url = '#'
        if n.related_announcement_id:
            url = f"/duyuru/{n.related_announcement_id}/"
        elif 'Duyuru' in n.title:
            title_clean = n.title.replace("Yeni Duyuru: ", "").strip()
            a = Announcement.objects.filter(title__icontains=title_clean).first()
            if a:
                url = f"/duyuru/{a.id}/"
        
        data.append({
            'id': n.id,
            'type': str(n.notification_type).upper(),
            'title': n.title,
            'message': n.message,
            'is_read': n.is_read,
            'url': url,
            'created_at': n.created_at.strftime('%d %b %H:%M')
        })
    return JsonResponse(data, safe=False)

@login_required
def announcement_detail(request, pk):
    announcement = get_object_or_404(Announcement, pk=pk, is_active=True)
    notif = request.user.notifications.filter(related_announcement=announcement).first()
    was_already_read = notif.is_read if notif else True
    
    if notif and not notif.is_read:
        notif.is_read = True
        notif.save()
        
    return render(request, 'core/announcement_detail.html', {
        'announcement': announcement,
        'was_already_read': was_already_read
    })

@login_required
def announcement_mark_unread(request, pk):
    announcement = get_object_or_404(Announcement, pk=pk)
    request.user.notifications.filter(related_announcement=announcement).update(is_read=False)
    messages.info(request, "Duyuru okunmadı olarak işaretlendi.")
    return redirect('dashboard')

def latest_announcement_api(request):
    a = Announcement.objects.filter(is_active=True).first()
    if a:
        return JsonResponse({
            'id': a.id,
            'title': a.title,
            'content': a.content,
            'created_at': a.created_at.strftime('%d %b %Y')
        })
    return JsonResponse({}, status=404)

def mark_notifications_read(request):
    if request.method == 'POST' and request.user.is_authenticated:
        request.user.notifications.filter(is_read=False).update(is_read=True)
        return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error'}, status=400)

@login_required
def update_budget(request):
    profile = request.user.profile
    if request.method == 'POST':
        form = BudgetUpdateForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Aylık bütçeniz güncellendi.")
            return redirect('dashboard')
    return redirect('dashboard')

@login_required
def submit_usage_survey(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            for sub_id, freq in data.items():
                Subscription.objects.filter(id=sub_id, user=request.user).update(usage_frequency=freq)
            
            request.user.profile.last_survey_date = date.today()
            request.user.profile.save()
            return JsonResponse({'status': 'ok'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error'}, status=400)

@login_required
def update_dashboard_layout(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            hidden_cards = data.get('hidden_cards', [])
            profile = request.user.profile
            profile.hidden_dashboard_cards = hidden_cards
            profile.save()
            return JsonResponse({'status': 'ok'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error'}, status=400)

@login_required
def dashboard(request):
    subscriptions = list(Subscription.objects.filter(user=request.user).select_related('currency'))
    subscriptions.sort(key=lambda x: x.next_billing_date)

    rates = get_exchange_rates()
    active_currencies = Currency.objects.filter(is_visible=True)

    profile = request.user.profile
    budget = float(profile.monthly_budget)
    hidden_cards = profile.hidden_dashboard_cards    
    currency_list = []
    for curr in active_currencies:
        code = curr.code.upper()
        api_code = 'TRY' if code == 'TL' else code
        rate = rates.get(api_code, 1)
        try:
            tl_value = 1 / float(rate) if rate and api_code != 'TRY' else 1.0
        except (ZeroDivisionError, ValueError):
            tl_value = 1.0
        currency_list.append({'code': code, 'rate': round(tl_value, 2)})

    total_monthly_try = 0
    total_yearly_try = 0
    chart_labels = []
    chart_data = []
    
    suggestions = []
    today = date.today()
    
    for sub in subscriptions:
        chart_labels.append(sub.platform_name)
        curr_code = str(sub.currency.code).upper() if sub.currency else 'TL'
        api_code = 'TRY' if curr_code == 'TL' else curr_code
        rate = rates.get(api_code, 1)
        
        try:
            amount_in_try = float(sub.amount) / float(rate) if rate else float(sub.amount)
        except (ZeroDivisionError, ValueError, TypeError):
            amount_in_try = float(sub.amount)
        
        monthly_equivalent_try = 0
        if sub.billing_period == 'monthly':
            monthly_equivalent_try = amount_in_try
            total_monthly_try += monthly_equivalent_try
            total_yearly_try += monthly_equivalent_try * 12
        elif sub.billing_period == 'yearly':
            total_yearly_try += amount_in_try
            if sub.billing_month == today.month:
                monthly_equivalent_try = amount_in_try
            else:
                monthly_equivalent_try = 0
            total_monthly_try += monthly_equivalent_try
        elif sub.billing_period == 'weekly':
            monthly_equivalent_try = amount_in_try * 4
            total_monthly_try += monthly_equivalent_try
            total_yearly_try += amount_in_try * 52
            
        chart_data.append(round(monthly_equivalent_try, 2))
        
        if sub.usage_frequency == 'never':
            suggestions.append(f"<strong>{sub.platform_name}</strong> için ayda {round(monthly_equivalent_try, 2)} TL ödüyorsun ama hiç kullanmıyorsun, iptal etmeyi düşünür müsün?")
        elif sub.usage_frequency == 'rarely':
            suggestions.append(f"<strong>{sub.platform_name}</strong> aboneliğini nadiren kullanıyorsun. {round(monthly_equivalent_try, 2)} TL tasarruf edebilirsin.")
            
    upcoming_subs = [s for s in subscriptions if 0 <= (s.next_billing_date - today).days <= 7]
    upcoming_notifications = [{'name': s.platform_name, 'logo': s.logo} for s in upcoming_subs]
    
    budget_status = None
    if budget > 0:
        percent = (total_monthly_try / budget) * 100
        budget_status = {
            'budget': budget,
            'percent': round(percent, 2),
            'current_total': round(total_monthly_try, 2),
            'is_over': total_monthly_try > budget,
            'diff': round(abs(total_monthly_try - budget), 2)
        }
        if total_monthly_try > budget:
            potential_savings = 0
            to_cancel = []
            sorted_by_usage = sorted(subscriptions, key=lambda x: (x.usage_frequency == 'never', x.usage_frequency == 'rarely'), reverse=True)
            for s in sorted_by_usage:
                if potential_savings < (total_monthly_try - budget):
                    curr_code = str(s.currency.code).upper() if s.currency else 'TL'
                    rate = rates.get('TRY' if curr_code == 'TL' else curr_code, 1)
                    s_amount_try = float(s.amount) / float(rate) if rate else float(s.amount)
                    s_monthly = 0
                    if s.billing_period == 'monthly':
                        s_monthly = s_amount_try
                    elif s.billing_period == 'yearly':
                        s_monthly = s_amount_try / 12
                    elif s.billing_period == 'weekly':
                        s_monthly = s_amount_try * 4
                        
                    potential_savings += s_monthly
                    to_cancel.append(s.platform_name)
            
            if to_cancel:
                suggestions.append(f"Bütçe hedefine ulaşmak için şu {len(to_cancel)} aboneliği iptal edebilirsin: <strong>{', '.join(to_cancel)}</strong>")

    show_survey = False
    if not profile.last_survey_date or profile.last_survey_date < date.today():
        if len(subscriptions) > 0:
            show_survey = True

    social_insights = []
    friends = Friendship.objects.filter(
        (Q(sender=request.user) | Q(receiver=request.user)),
        status='ACCEPTED'
    )
    
    friend_ids = [f.receiver.id if f.sender == request.user else f.sender.id for f in friends]
            
    if friend_ids:
        friend_subs = Subscription.objects.filter(user_id__in=friend_ids)
        if friend_subs.exists():
            user_platform_names = [sub.platform_name.lower() for sub in subscriptions]
            popular_subs = friend_subs.values('platform_name').annotate(count=Count('id')).order_by('-count')
            for p in popular_subs:
                platform = escape(p['platform_name'])
                count = p['count']
                if platform.lower() not in user_platform_names and count >= 1:
                    popular_messages = [
                        f"Senin grubunda {count} arkadaşın <strong>{platform}</strong> kullanıyor. Belki sen de denemek istersin?",
                        f"Grubundaki {count} kişi çoktan <strong>{platform}</strong> kullanıcısı oldu. Trende katılmaya ne dersin?",
                        f"Arkadaşların <strong>{platform}</strong> hakkında konuşuyor olmalı. Tam {count} kişi abone!",
                        f"Görünüşe göre <strong>{platform}</strong> arkadaş çevrende çok popüler. Onlara katılıp eğlenceyi paylaşabilirsin."
                    ]
                    social_insights.append({
                        'icon': random.choice(['🔥', '⭐', '✨', '🚀']),
                        'color': 'amber-500',
                        'title': 'Popüler Tercih',
                        'desc': random.choice(popular_messages)
                    })
                    break
                    
            friends_profiles = Profile.objects.filter(user_id__in=friend_ids, monthly_budget__gt=0)
            if friends_profiles.exists():
                avg_budget = sum([p.monthly_budget for p in friends_profiles]) / friends_profiles.count()
                if budget > 0 and budget < avg_budget:
                    budget_friendly_messages = [
                        f"Tebrikler! Grubundaki ortalama bütçe hedefine (₺{round(avg_budget)}) göre daha tasarruflusun.",
                        f"Arkadaşlarının ortalama bütçesi ₺{round(avg_budget)} iken sen çok daha iyi bir hedef belirlemişsin. Aynen böyle devam!",
                        f"Harika gidiyorsun! Arkadaşlarının ortalamasından (₺{round(avg_budget)}) daha düşük bir bütçe hedefin var.",
                        f"Finansal bir dahi! Ortalama ₺{round(avg_budget)} olan arkadaş grubundan çok daha az harcıyorsun."
                    ]
                    social_insights.append({
                        'icon': random.choice(['🏆', '🥇', '💰', '💸']),
                        'color': 'success',
                        'title': 'Bütçe Dostu',
                        'desc': random.choice(budget_friendly_messages)
                    })
                elif budget > 0 and budget > avg_budget:
                    big_spender_messages = [
                        f"Arkadaşlarının ortalama bütçe hedefi ₺{round(avg_budget)} iken senin hedefin biraz yüksek kalıyor.",
                        f"Dikkat! Ortalama ₺{round(avg_budget)} olan arkadaş grubuna göre biraz fazla harcıyor olabilir misin?",
                        f"Senin hedefin arkadaşlarının ₺{round(avg_budget)} olan ortalamasından daha yüksek. İptal edebileceğin bir şeyler var mı?",
                        f"Grup ortalaması ₺{round(avg_budget)}! Belki de bazı abonelikleri gözden geçirme vaktin gelmiştir."
                    ]
                    social_insights.append({
                        'icon': random.choice(['👀', '⚠️', '📉', '🤔']),
                        'color': 'warning',
                        'title': 'Biraz Harcamacı?',
                        'desc': random.choice(big_spender_messages)
                    })
    else:
        no_friend_messages = [
            "Sisteme arkadaşlarını ekleyerek onların neler izlediğini ve dinlediğini keşfedebilirsin.",
            "Burada yapayalnızsın! Arama kısmından arkadaşlarını bulup rekabete katıl.",
            "Aboneliklerini kimseyle karşılaştıramıyorum çünkü henüz arkadaş eklememişsin.",
            "Tasarruf yolculuğu arkadaşlarla daha eğlencelidir! Birilerini davet etmeye ne dersin?",
            "Acaba arkadaşların hangi platformları kullanıyor? Onları ekleyip öğrenmek ister misin?"
        ]
        social_insights.append({
            'icon': random.choice(['👋', '👥', '🔍', '👻', '🌱']),
            'color': 'primary',
            'title': 'Yalnız Görünüyorsun',
            'desc': random.choice(no_friend_messages)
        })

    all_tips = [
        "Aboneliklerinizi kullanım sıklığına göre düzenleyerek tasarruf edebilirsiniz.",
        "Bütçe hedefinizi aşmamak için gereksiz abonelikleri iptal etmeyi düşünün.",
        "Döviz kurlarındaki değişimler abonelik maliyetlerinizi etkileyebilir.",
        "Yıllık ödeme planları genellikle aylık ödemelere göre daha ekonomiktir.",
        "Kullanmadığınız abonelikler cüzdanınızdaki gizli deliklerdir.",
        "Abonelik Takip ile finansal özgürlüğünüzü yönetin!"
    ]
    daily_tip = random.choice(all_tips)

    system_setting = SystemSetting.objects.first()
    chat_rules = system_setting.chat_rules if system_setting else "Lütfen saygılı olun."

    context = {
        'subscriptions': subscriptions,
        'upcoming_subs': upcoming_subs,
        'total_monthly': round(total_monthly_try, 2),
        'total_yearly': round(total_yearly_try, 2),
        'active_count': len(subscriptions),
        'chart_labels': json.dumps(chart_labels),
        'chart_data': json.dumps(chart_data),
        'upcoming_notifications': json.dumps(upcoming_notifications),
        'currency_list': currency_list,
        'suggestions': suggestions,
        'budget_status': budget_status,
        'budget_form': BudgetUpdateForm(instance=profile),
        'show_survey': show_survey,
        'daily_tip': daily_tip,
        'social_insights': social_insights,
        'now': timezone.now(),
        'chat_rules': chat_rules,
        'hidden_cards': json.dumps(hidden_cards),
        'survey_subs': [{'id': s.id, 'name': s.platform_name} for s in subscriptions]
    }
    return render(request, 'core/dashboard.html', context)

@login_required
def subscription_create(request):
    has_platforms = ReadyPlatform.objects.all().prefetch_related('packages')
    if request.method == 'POST':
        form = SubscriptionForm(request.POST)
        if form.is_valid():
            sub = form.save(commit=False)
            sub.user = request.user
            sub.save()
            messages.success(request, "Abonelik başarıyla eklendi.")
            return redirect('dashboard')
    else:
        form = SubscriptionForm()
    return render(request, 'core/subscription_form.html', {'form': form, 'title': 'Yeni Abonelik Ekle', 'has_platforms': has_platforms})

@login_required
def subscription_create_from_has(request, has_id):
    pkg_obj = get_object_or_404(ReadyPackage, pk=has_id)
    initial_data = {
        'platform_name': pkg_obj.platform.name,
        'package_name': pkg_obj.name,
        'amount': pkg_obj.amount,
        'currency': pkg_obj.currency,
        'billing_period': pkg_obj.billing_period,
    }
    if request.method == 'POST':
        form = SubscriptionForm(request.POST)
        if form.is_valid():
            sub = form.save(commit=False)
            sub.user = request.user
            sub.logo = pkg_obj.platform.logo
            sub.save()
            messages.success(request, f"{pkg_obj.platform.name} başarıyla eklendi.")
            return redirect('dashboard')
    else:
        form = SubscriptionForm(initial=initial_data)
    return render(request, 'core/subscription_form.html', {'form': form, 'title': f"{pkg_obj.platform.name} ({pkg_obj.name}) Aboneliğini Onayla", 'has_platforms': None})

@login_required
def subscription_update(request, pk):
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
    if request.method == 'POST':
        form = SubscriptionForm(request.POST, instance=sub)
        if form.is_valid():
            form.save()
            messages.success(request, "Abonelik başarıyla güncellendi.")
            return redirect('dashboard')
    else:
        form = SubscriptionForm(instance=sub)
    return render(request, 'core/subscription_form.html', {'form': form, 'title': 'Aboneliği Düzenle', 'subscription': sub})

@login_required
def subscription_delete(request, pk):
    sub = get_object_or_404(Subscription, pk=pk, user=request.user)
    if request.method == 'POST':
        sub.delete()
        messages.success(request, "Abonelik başarıyla silindi.")
        return redirect('dashboard')
    return render(request, 'core/subscription_confirm_delete.html', {'subscription': sub})

def get_global_room():
    room, _ = ChatRoom.objects.get_or_create(name='Global Sohbet', is_global=True)
    return room

@login_required
def chat_messages_api(request):
    room_id = request.GET.get('room_id')
    since_id = request.GET.get('since_id')
    
    if room_id:
        room = get_object_or_404(ChatRoom, id=room_id)
        if not room.is_global and not room.participants.filter(id=request.user.id).exists():
            return JsonResponse({'error': 'Bu odaya erişiminiz yok.'}, status=403)
    else:
        room = get_global_room()
        
    messages_query = ChatMessage.objects.filter(room=room)
    
    if since_id:
        messages_query = messages_query.filter(id__gt=since_id).order_by('created_at')
    else:
        messages_query = messages_query.order_by('-created_at')
        if not (request.user.has_perm('accounts.view_full_chat_history') or request.user.is_superuser):
            messages_query = messages_query[:50]
        
        messages_list = list(messages_query)
        messages_list.reverse()
        messages_query = messages_list
    
    data = []
    is_viewer_moderator = request.user.has_perm('accounts.moderate_chat') or request.user.is_superuser

    # Sabitlenmiş mesaj bilgisini de ekleyelim
    pinned_msg_obj = ChatMessage.objects.filter(room=room, is_pinned=True).first()
    pinned_data = None
    if pinned_msg_obj:
        pinned_data = {
            'id': pinned_msg_obj.id,
            'content': pinned_msg_obj.content
        }

    for msg in messages_query:
        # Mesajı gönderen moderatör mü? (UI'da buton yetkileri için)
        is_sender_moderator = msg.sender.has_perm('accounts.moderate_chat') or msg.sender.is_superuser
        
        # Dinamik Etiket (Tag) belirleme - Sadece izin varsa gönder
        sender_tag = ""
        if msg.sender.has_perm('accounts.show_tag_in_chat') or msg.sender.is_superuser:
            if msg.sender.is_superuser:
                sender_tag = "ADMİN"
            else:
                group = msg.sender.groups.first()
                if group:
                    sender_tag = group.name.upper()

        data.append({
            'id': msg.id,
            'sender_id': msg.sender.id,
            'sender_username': msg.sender.username,
            'sender_picture': msg.sender.profile.profile_picture.url if msg.sender.profile.profile_picture else None,
            'content': msg.content,
            'created_at': msg.created_at.strftime('%H:%M'),
            'is_pinned': msg.is_pinned,
            'is_announcement': msg.is_announcement,
            'is_sender_moderator': is_sender_moderator,
            'is_viewer_moderator': is_viewer_moderator,
            'sender_tag': sender_tag,
            'is_me': msg.sender == request.user
        })
    return JsonResponse({'messages': data, 'room_name': room.name, 'is_global': room.is_global, 'pinned_message': pinned_data}, safe=False)

@login_required
def chat_send_api(request):
    if not (request.user.has_perm('accounts.send_chat_message') or request.user.is_superuser):
        return JsonResponse({'error': 'Mesaj gönderme yetkiniz yok.'}, status=403)
        
    if request.method == 'POST':
        profile = request.user.profile
        if not profile.has_accepted_chat_rules:
            return JsonResponse({'error': 'Kuralları kabul etmelisiniz.'}, status=403)
            
        if profile.chat_banned_until and profile.chat_banned_until > now():
            return JsonResponse({'error': 'Sohbetten uzaklaştırıldınız.'}, status=403)
            
        try:
            data = json.loads(request.body)
            content = data.get('content', '').strip()
            is_announcement = data.get('is_announcement', False)
            room_id = data.get('room_id')
            
            if not content:
                return JsonResponse({'error': 'Boş mesaj gönderilemez.'}, status=400)
            
            if room_id:
                room = get_object_or_404(ChatRoom, id=room_id)
                if not room.is_global and not room.participants.filter(id=request.user.id).exists():
                    return JsonResponse({'error': 'Erişim reddedildi.'}, status=403)
            else:
                room = get_global_room()
                
            if is_announcement and not (request.user.has_perm('accounts.send_global_announcement') or request.user.is_superuser):
                is_announcement = False
                
            msg = ChatMessage.objects.create(
                room=room,
                sender=request.user,
                content=content[:500],
                is_announcement=is_announcement
            )
            return JsonResponse({'status': 'success'})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    return JsonResponse({'error': 'Invalid method'}, status=405)

@login_required
def chat_moderate_api(request):
    if not (request.user.has_perm('accounts.moderate_chat') or request.user.is_superuser):
        return JsonResponse({'error': 'Yetkiniz yok.'}, status=403)
        
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            action = data.get('action')
            
            if action == 'clear':
                if not (request.user.has_perm('accounts.clear_chat') or request.user.is_superuser):
                    return JsonResponse({'error': 'Sohbeti temizleme yetkiniz yok.'}, status=403)
                
                period = data.get('period', 'all')
                room_id = data.get('room_id')
                if room_id:
                    room = get_object_or_404(ChatRoom, id=room_id)
                else:
                    room = get_global_room()
                
                msgs = ChatMessage.objects.filter(room=room)
                if period == 'hour':
                    msgs = msgs.filter(created_at__gt=now() - timedelta(hours=1))
                elif period == 'day':
                    msgs = msgs.filter(created_at__gt=now() - timedelta(days=1))
                
                count = msgs.count()
                msgs.delete()
                return JsonResponse({'status': 'success', 'deleted_count': count})

            if action == 'chat_ban':
                user_id = data.get('user_id')
                hours = int(data.get('hours', 24))
                target_user = get_object_or_404(User, id=user_id)
                target_user.profile.chat_banned_until = now() + timedelta(hours=hours)
                target_user.profile.save()
                return JsonResponse({'status': 'success'})

            msg_id = data.get('message_id')
            msg = ChatMessage.objects.get(id=msg_id)
            
            if action == 'delete':
                msg.delete()
                return JsonResponse({'status': 'deleted'})
            elif action == 'pin':
                ChatMessage.objects.filter(room=msg.room, is_pinned=True).update(is_pinned=False)
                msg.is_pinned = True
                msg.save()
                return JsonResponse({'status': 'pinned'})
            elif action == 'unpin':
                ChatMessage.objects.filter(room=msg.room, is_pinned=True).update(is_pinned=False)
                return JsonResponse({'status': 'unpinned'})
        except ChatMessage.DoesNotExist:
            return JsonResponse({'error': 'Mesaj bulunamadı.'}, status=404)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    return JsonResponse({'error': 'Invalid method'}, status=405)

@login_required
def chat_accept_rules_api(request):
    if request.method == 'POST':
        profile = request.user.profile
        profile.has_accepted_chat_rules = True
        profile.save()
        return JsonResponse({'status': 'success'})
    return JsonResponse({'error': 'Invalid method'}, status=405)
