from django.db import models
from django.contrib.auth.models import Group, User

class GroupHierarchy(models.Model):
    group = models.OneToOneField(Group, on_delete=models.CASCADE, related_name='hierarchy')
    rank = models.PositiveIntegerField(default=0, verbose_name="Hiyerarşi Sırası")

    class Meta:
        ordering = ['rank']
        verbose_name = "Grup Hiyerarşisi"
        verbose_name_plural = "Grup Hiyerarşileri"

    def __str__(self):
        return f"{self.group.name} (Sıra: {self.rank})"

class SystemSetting(models.Model):
    default_role = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Yeni Üyeler İçin Standart Rol")
    chat_rules = models.TextField(default="Lütfen saygılı olun. Spam, küfür veya yasa dışı içerik paylaşmak anında uzaklaştırma sebebidir.", verbose_name="Sohbet Kuralları")

    class Meta:
        verbose_name = "Sistem Ayarı"
        verbose_name_plural = "Sistem Ayarları"
        permissions = [
            ("can_edit_dashboard", "Düzenleme Özelliği: Pano kartlarını gizleme ve ekleme yetkisi."),
            ("can_ban_users", "Kullanıcı Moderasyonu: Kullanıcıları banlayabilme yetkisi."),
            ("can_suspend_users", "Kullanıcı Moderasyonu: Kullanıcıları uzaklaştırabilme (suspend) yetkisi."),
            ("view_system_logs", "Sistem: Sistem günlüklerini (logs) görüntüleyebilme yetkisi."),
            ("manage_hierarchy", "Hiyerarşi: Rol sıralamasını ve hiyerarşiyi düzenleyebilme yetkisi."),
            ("can_ban_without_reason", "Ceza: Sebep belirtmeden ban atabilme yetkisi."),
            ("can_suspend_without_reason", "Ceza: Sebep belirtmeden uzaklaştırma atabilme yetkisi."),
            ("view_admin_panel", "Sistem: Yönetici paneline giriş yapabilme yetkisi."),
        ]

    def __str__(self):
        return "Sistem Yapılandırması"

class Announcement(models.Model):
    title = models.CharField(max_length=200, verbose_name="Duyuru Başlığı")
    content = models.TextField(verbose_name="Duyuru İçeriği")
    is_active = models.BooleanField(default=True, verbose_name="Aktif")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Duyuru"
        verbose_name_plural = "Duyurular"

    def __str__(self):
        return self.title

class SystemLog(models.Model):
    LEVEL_CHOICES = [
        ('INFO', 'Bilgi'),
        ('WARNING', 'Uyarı'),
        ('ERROR', 'Hata'),
        ('CRITICAL', 'Kritik'),
    ]
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES, default='INFO', verbose_name="Seviye")
    message = models.TextField(verbose_name="Mesaj")
    detail = models.JSONField(null=True, blank=True, verbose_name="Detaylar")
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Kullanıcı")
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name="IP Adresi")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Tarih")

    @property
    def detail_json(self):
        import json
        return json.dumps(self.detail) if self.detail else "{}"

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Sistem Günlüğü"
        verbose_name_plural = "Sistem Günlükleri"

    def __str__(self):
        return f"{self.created_at} - {self.level}: {self.message[:50]}"