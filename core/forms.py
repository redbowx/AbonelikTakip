from django import forms
from .models import Subscription, Currency

MONTH_CHOICES = [
    (1, 'Ocak'), (2, 'Şubat'), (3, 'Mart'), (4, 'Nisan'),
    (5, 'Mayıs'), (6, 'Haziran'), (7, 'Temmuz'), (8, 'Ağustos'),
    (9, 'Eylül'), (10, 'Ekim'), (11, 'Kasım'), (12, 'Aralık')
]

class SubscriptionForm(forms.ModelForm):
    billing_day = forms.IntegerField(
        min_value=1, max_value=31, 
        label="Yenileme Günü",
        widget=forms.NumberInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] text-[var(--color-content)]', 'placeholder': 'Örn: 15'})
    )
    billing_month = forms.TypedChoiceField(
        choices=[('', 'Sadece Yıllık için Seçin')] + MONTH_CHOICES,
        required=False,
        coerce=int,
        empty_value=None,
        label="Yenileme Ayı (Yıllık İse)",
        widget=forms.Select(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] text-[var(--color-content)]'})
    )
    currency = forms.ModelChoiceField(
        queryset=Currency.objects.all(),
        label="Para Birimi",
        widget=forms.Select(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] text-[var(--color-content)]'})
    )

    class Meta:
        model = Subscription
        exclude = ['user', 'logo'] # Logoyu otomatik çekeceğiz, formdan gizledik.
        widgets = {
            'platform_name': forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] text-[var(--color-content)]', 'placeholder': 'Örn: Netflix, Spotify'}),
            'package_name': forms.TextInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] text-[var(--color-content)]', 'placeholder': 'Örn: Premium'}),
            'amount': forms.NumberInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] text-[var(--color-content)]'}),
            'billing_period': forms.Select(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] text-[var(--color-content)]'}),
            'usage_frequency': forms.Select(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] text-[var(--color-content)]'}),
        }
        
    def clean(self):
        cleaned_data = super().clean()
        period = cleaned_data.get('billing_period')
        month = cleaned_data.get('billing_month')
        
        if period == 'yearly' and not month:
            self.add_error('billing_month', "Yıllık abonelikler için bir ay seçmelisiniz.")
        
        # Eğer aylıksa, ay bilgisi tutmaya gerek yok.
        if period != 'yearly':
            cleaned_data['billing_month'] = None
            
        return cleaned_data