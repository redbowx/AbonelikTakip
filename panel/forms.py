from django import forms
from django.contrib.auth.models import User, Group
from core.models import ReadyPlatform, ReadyPackage, Currency
from .models import SystemSetting, Announcement

class UserForm(forms.ModelForm):
    groups = forms.ModelMultipleChoiceField(
        queryset=Group.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'mr-2'}),
        label="Roller"
    )
    class Meta:
        model = User
        fields = ['username', 'email', 'is_active', 'groups']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
            'email': forms.EmailInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
        }

class RoleForm(forms.ModelForm):
    class Meta:
        model = Group
        fields = ['name']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'})
        }

class ReadyPlatformForm(forms.ModelForm):
    class Meta:
        model = ReadyPlatform
        fields = ['name', 'logo', 'scraping_enabled']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
            'logo': forms.URLInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]', 'placeholder': 'Opsiyonel: Logo URL'}),
        }

class ReadyPackageForm(forms.ModelForm):
    currency = forms.ModelChoiceField(queryset=Currency.objects.all(), label="Para Birimi", widget=forms.Select(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}))
    class Meta:
        model = ReadyPackage
        fields = ['name', 'amount', 'currency', 'billing_period', 'plan_url', 'price_selector', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
            'amount': forms.NumberInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
            'billing_period': forms.Select(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
            'plan_url': forms.URLInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
            'price_selector': forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
        }

class CurrencyForm(forms.ModelForm):
    class Meta:
        model = Currency
        fields = ['code', 'name', 'is_visible']
        widgets = {
            'code': forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
            'name': forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
        }

class SystemSettingForm(forms.ModelForm):
    class Meta:
        model = SystemSetting
        fields = ['default_role', 'chat_rules']
        widgets = {
            'default_role': forms.Select(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
            'chat_rules': forms.Textarea(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'})
        }

class UserSuspendForm(forms.Form):
    days = forms.ChoiceField(
        choices=[(1, '1 Gün'), (3, '3 Gün'), (7, '1 Hafta'), (15, '15 Gün'), (30, '1 Ay'), (90, '3 Ay'), (365, '1 Yıl')],
        label="Uzaklaştırma Süresi",
        widget=forms.Select(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'})
    )
    without_reason = forms.BooleanField(required=False, label="Sebepsiz Uzaklaştır", widget=forms.CheckboxInput(attrs={'class': 'mr-2', 'onchange': 'toggleReason(this)'}))
    reason = forms.CharField(max_length=255, required=False, label="Uzaklaştırma Sebebi", widget=forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]', 'placeholder': 'Örn: Topluluk kuralları ihlali'}))

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get('without_reason') and not cleaned_data.get('reason'):
            raise forms.ValidationError("Lütfen bir sebep belirtin veya 'Sebepsiz' seçeneğini işaretleyin.")
        return cleaned_data

class UserBanForm(forms.Form):
    without_reason = forms.BooleanField(required=False, label="Sebepsiz Banla", widget=forms.CheckboxInput(attrs={'class': 'mr-2', 'onchange': 'toggleReason(this)'}))
    reason = forms.CharField(max_length=255, required=False, label="Banlama Sebebi", widget=forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]', 'placeholder': 'Örn: Sürekli spam ve reklam'}))

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get('without_reason') and not cleaned_data.get('reason'):
            raise forms.ValidationError("Lütfen bir sebep belirtin veya 'Sebepsiz' seçeneğini işaretleyin.")
        return cleaned_data

class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ['title', 'content', 'is_active']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md text-[var(--color-content)]'}),
            'content': forms.Textarea(attrs={'class': 'hidden'}),
        }
