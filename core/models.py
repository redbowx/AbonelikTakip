from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from datetime import date
import calendar

class Currency(models.Model):
    code = models.CharField(max_length=10, unique=True, verbose_name="Para Birimi Kodu (Örn: TL, USD)")
    name = models.CharField(max_length=50, verbose_name="Para Birimi Adı")
    rate = models.DecimalField(max_digits=10, decimal_places=4, default=1.0, verbose_name="Kur Oranı (1 Birim = X TL)")
    is_visible = models.BooleanField(default=True, verbose_name="Listede Göster")
    
    def __str__(self):
        return self.code

class Subscription(models.Model):
    PERIOD_CHOICES = (
        ('monthly', 'Aylık'),
        ('yearly', 'Yıllık'),
        ('weekly', 'Haftalık'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='subscriptions')
    platform_name = models.CharField(max_length=100, verbose_name="Platform / Uygulama İsmi")
    package_name = models.CharField(max_length=100, blank=True, null=True, verbose_name="Paket İsmi (Opsiyonel)")
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Tutar")
    currency = models.ForeignKey(Currency, on_delete=models.SET_NULL, null=True, verbose_name="Para Birimi")
    billing_period = models.CharField(max_length=20, choices=PERIOD_CHOICES, default='monthly', verbose_name="Yenileme Periyodu")
    
    billing_day = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(31)], verbose_name="Yenileme Günü", default=1)
    billing_month = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)], blank=True, null=True, verbose_name="Yenileme Ayı (Yıllık için)")
    
    USAGE_CHOICES = (
        ('daily', 'Her gün kullanıyorum'),
        ('weekly', 'Haftada birkaç kez'),
        ('rarely', 'Nadiren kullanıyorum'),
        ('never', 'Hiç kullanmıyorum'),
    )
    usage_frequency = models.CharField(max_length=20, choices=USAGE_CHOICES, default='daily', verbose_name="Kullanım Sıklığı")
    
    logo = models.URLField(blank=True, null=True, verbose_name="Platform Logosu (URL)")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.logo and self.platform_name:
            domain = self.platform_name.lower().replace(" ", "")
            if not domain.endswith(".com"):
                domain += ".com"
            self.logo = f"https://www.google.com/s2/favicons?domain={domain}&sz=128"
        super().save(*args, **kwargs)

    @property
    def next_billing_date(self):
        today = date.today()
        
        # Haftalık Abonelik Mantığı
        if self.billing_period == 'weekly':
            # Kayıt tarihinden (created_at) veya son ödemeden itibaren 7 gün sonrasını bul
            # Basitlik için: Bugünden sonraki ilk yenileme gününü bulalım
            # Eğer abonelik yeni oluşturulmuşsa created_at kullanılır
            start_date = self.created_at.date() if self.created_at else today
            days_passed = (today - start_date).days
            weeks_passed = days_passed // 7
            next_date = start_date + timedelta(days=(weeks_passed + 1) * 7)
            return next_date

        target_year = today.year
        target_month = self.billing_month if self.billing_period == 'yearly' and self.billing_month else today.month
        try:
            last_day = calendar.monthrange(target_year, target_month)[1]
            safe_day = min(self.billing_day, last_day)
            target_date = date(target_year, target_month, safe_day)
        except ValueError:
            target_date = today
        if target_date < today:
            if self.billing_period == 'yearly':
                target_year += 1
            else:
                target_month += 1
                if target_month > 12:
                    target_month = 1
                    target_year += 1
            last_day = calendar.monthrange(target_year, target_month)[1]
            safe_day = min(self.billing_day, last_day)
            target_date = date(target_year, target_month, safe_day)
        return target_date

class ReadyPlatform(models.Model):
    name = models.CharField(max_length=100, verbose_name="Platform İsmi")
    website_url = models.URLField(blank=True, null=True, verbose_name="Platform Web Adresi")
    logo = models.URLField(blank=True, null=True, verbose_name="Platform Logosu (URL)")
    scraping_enabled = models.BooleanField(default=True, verbose_name="Otomatik Fiyat Takibi Açık")
    last_scraped = models.DateTimeField(null=True, blank=True, verbose_name="Son Veri Çekme")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.logo and self.name:
            domain = self.name.lower().replace(" ", "")
            if not domain.endswith(".com"):
                domain += ".com"
            self.logo = f"https://www.google.com/s2/favicons?domain={domain}&sz=128"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class ReadyPackage(models.Model):
    PERIOD_CHOICES = (
        ('monthly', 'Aylık'),
        ('yearly', 'Yıllık'),
        ('weekly', 'Haftalık'),
    )
    
    platform = models.ForeignKey(ReadyPlatform, on_delete=models.CASCADE, related_name='packages', verbose_name="Platform")
    name = models.CharField(max_length=100, verbose_name="Paket İsmi")
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Tutar")
    currency = models.ForeignKey(Currency, on_delete=models.SET_NULL, null=True, verbose_name="Para Birimi")
    billing_period = models.CharField(max_length=20, choices=PERIOD_CHOICES, default='monthly', verbose_name="Yenileme Periyodu")
    
    # Scraping Fields
    plan_url = models.URLField(blank=True, null=True, verbose_name="Fiyat Sayfası URL")
    price_selector = models.CharField(max_length=500, blank=True, null=True, verbose_name="CSS Seçici (Fiyat için)")
    price_history = models.JSONField(default=list, blank=True, verbose_name="Fiyat Geçmişi")
    last_price_update = models.DateTimeField(null=True, blank=True, verbose_name="Son Fiyat Güncelleme")
    is_active = models.BooleanField(default=True, verbose_name="Aktif")

    def __str__(self):
        curr = self.currency.code if self.currency else ''
        return f"{self.platform.name} - {self.name} ({self.amount} {curr})"

class PriceHistory(models.Model):
    package = models.ForeignKey(ReadyPackage, on_delete=models.CASCADE, related_name='price_history_items')
    price = models.DecimalField(max_digits=10, decimal_places=2)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-recorded_at']
        verbose_name = "Fiyat Geçmişi Kaydı"
        verbose_name_plural = "Fiyat Geçmişi Kayıtları"

    def __str__(self):
        return f"{self.package.name} - {self.price} TL ({self.recorded_at.date()})"

class PriceChangeLog(models.Model):
    plan = models.ForeignKey(ReadyPackage, on_delete=models.CASCADE, related_name='change_logs')
    old_price = models.DecimalField(max_digits=10, decimal_places=2)
    new_price = models.DecimalField(max_digits=10, decimal_places=2)
    change_percentage = models.FloatField()
    changed_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ['-changed_at']

class Notification(models.Model):
    TYPES = (
        ('PRICE_INCREASE', 'Fiyat Artışı'),
        ('PRICE_DECREASE', 'Fiyat Azalışı'),
        ('RENEWAL_REMINDER', 'Yenileme Hatırlatıcı'),
        ('ANNOUNCEMENT', 'Duyuru'),
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=20, choices=TYPES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    related_plan = models.ForeignKey(ReadyPackage, on_delete=models.SET_NULL, null=True, blank=True)
    related_announcement = models.ForeignKey('panel.Announcement', on_delete=models.CASCADE, null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

class ChatRoom(models.Model):
    name = models.CharField(max_length=100, blank=True, null=True, verbose_name="Oda İsmi")
    is_global = models.BooleanField(default=False, verbose_name="Global Sohbet Odası")
    participants = models.ManyToManyField(User, related_name='chat_rooms', blank=True, verbose_name="Katılımcılar")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name if self.name else f"Sohbet Odası {self.id}"

class ChatMessage(models.Model):
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='messages', verbose_name="Oda")
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages', verbose_name="Gönderen")
    content = models.TextField(verbose_name="Mesaj")
    is_pinned = models.BooleanField(default=False, verbose_name="Sabitlenmiş Mesaj")
    is_announcement = models.BooleanField(default=False, verbose_name="Duyuru Mesajı")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = "Sohbet Mesajı"
        verbose_name_plural = "Sohbet Mesajları"

    def __str__(self):
        return f"{self.sender.username}: {self.content[:30]}"