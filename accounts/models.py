from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    profile_picture = models.ImageField(upload_to='profile_pics/', null=True, blank=True, verbose_name="Profil Fotoğrafı")
    suspended_until = models.DateTimeField(null=True, blank=True, verbose_name="Uzaklaştırma Bitiş Tarihi")
    monthly_budget = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Aylık Abonelik Bütçesi")
    last_survey_date = models.DateField(null=True, blank=True, verbose_name="Son Kullanım Anketi Tarihi")
    share_subscriptions = models.BooleanField(default=False, verbose_name="Aboneliklerimi Arkadaşlarım Görebilsin")
    
    # Yeni Gizlilik Ayarları
    show_membership_date = models.BooleanField(default=True, verbose_name="Üyelik Tarihim Gizli Olmasın")
    show_friend_count = models.BooleanField(default=True, verbose_name="Arkadaş Sayım Gizli Olmasın")
    show_friend_list = models.BooleanField(default=True, verbose_name="Arkadaşlarım Listesi Gizli Olmasın")
    
    # Sohbet ve Moderasyon
    has_accepted_chat_rules = models.BooleanField(default=False, verbose_name="Sohbet Kurallarını Kabul Etti")
    chat_banned_until = models.DateTimeField(null=True, blank=True, verbose_name="Sohbetten Uzaklaştırma Bitiş Tarihi")
    last_activity = models.DateTimeField(null=True, blank=True)

    def is_online(self):
        if not self.last_activity:
            return False
        from django.utils import timezone
        return timezone.now() < self.last_activity + timezone.timedelta(minutes=5)
    
    VISIBILITY_CHOICES = [
        ('PRIVATE', 'Sadece Ben'),
        ('FRIENDS', 'Sadece Arkadaşlarım'),
        ('PUBLIC', 'Herkes'),
    ]
    stats_visibility = models.CharField(
        max_length=10, 
        choices=VISIBILITY_CHOICES, 
        default='FRIENDS', 
        verbose_name="Harcama ve Abonelik Sayısı Görünürlüğü"
    )
    hidden_dashboard_cards = models.JSONField(default=list, blank=True, verbose_name="Gizli Pano Kartları")

    class Meta:
        permissions = [
            ("view_user_email", "Kullanıcı e-postalarını görebilir"),
            ("moderate_chat", "Sohbet moderasyonu yapabilir (mesaj silme, sabitleme, banlama)"),
            ("send_global_announcement", "Global sohbette duyuru gönderebilir"),
            ("warn_users", "Kullanıcılara uyarı ekleyebilir"),
            ("view_full_chat_history", "Tüm sohbet geçmişini görebilir"),
            ("clear_chat", "Sohbeti temizleyebilir"),
            ("send_chat_message", "Sohbete mesaj gönderebilir"),
            ("show_tag_in_chat", "Sohbette yetki etiketi görünebilir"),
        ]

    def __str__(self):
        return self.user.username

class UserWarning(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='warnings', verbose_name="Kullanıcı")
    moderator = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='given_warnings', verbose_name="Uyarıyı Veren")
    reason = models.TextField(verbose_name="Sebep")
    points = models.IntegerField(default=1, verbose_name="Ceza Puanı (Maks 3)")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Kullanıcı Uyarısı"
        verbose_name_plural = "Kullanıcı Uyarıları"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} - {self.points} Puan ({self.created_at.strftime('%Y-%m-%d')})"

class Friendship(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Bekliyor'),
        ('ACCEPTED', 'Kabul Edildi'),
        ('REJECTED', 'Reddedildi'),
    ]
    
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_friend_requests')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_friend_requests')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('sender', 'receiver')
        verbose_name = "Arkadaşlık"
        verbose_name_plural = "Arkadaşlıklar"

    def __str__(self):
        return f"{self.sender.username} -> {self.receiver.username} ({self.status})"

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    if not hasattr(instance, 'profile'):
        Profile.objects.create(user=instance)
    instance.profile.save()