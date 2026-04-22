from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django import forms
from .models import Profile

class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(
        required=False, 
        label="E-posta (İsteğe Bağlı)", 
        help_text="Şifrenizi unuttuğunuzda hesabınızı kurtarmak ve geçici şifre alabilmek için e-posta adresinizi girebilirsiniz."
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = UserCreationForm.Meta.fields + ('email',)

    def clean_username(self):
        # Django'nun varsayılan doğrulamalarını (geçersiz karakterler vs.) çalıştır
        username = super().clean_username()
        if username:
            # Büyük/küçük harf duyarsız (case-insensitive) olarak kullanıcı adını ara
            if User.objects.filter(username__iexact=username).exists():
                raise forms.ValidationError("Bu kullanıcı adı zaten alınmış. Lütfen büyük/küçük harf farkı olmaksızın farklı bir isim seçin.")
        return username

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data.get('email')
        # Eğer kullanıcı adı 'admin' ise ona yönetici yetkisi ver
        if user.username.lower() == 'admin':
            user.is_staff = True
            user.is_superuser = True
        if commit:
            user.save()
        return user

class BudgetUpdateForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['monthly_budget']
        widgets = {
            'monthly_budget': forms.NumberInput(attrs={'class': 'w-full px-3 py-2 bg-[var(--color-background)] border border-[var(--color-border)] rounded-md focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] text-[var(--color-content)]', 'placeholder': 'Örn: 500'})
        }

class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['profile_picture', 'monthly_budget', 'share_subscriptions', 'show_membership_date', 'show_friend_count', 'show_friend_list', 'stats_visibility']
        labels = {
            'profile_picture': 'Profil Fotoğrafı (Maks. 2MB)',
            'monthly_budget': 'Aylık Bütçe Hedefi (₺)',
            'share_subscriptions': 'Aboneliklerimi Arkadaşlarım Görebilsin',
            'show_membership_date': 'Üyelik Tarihim Gizli Olmasın',
            'show_friend_count': 'Arkadaş Sayım Gizli Olmasın',
            'show_friend_list': 'Arkadaşlarım Listesi Gizli Olmasın',
            'stats_visibility': 'Harcama ve Abonelik Sayısı Görünürlüğü'
        }
        widgets = {
            'profile_picture': forms.FileInput(attrs={'class': 'w-full px-4 py-3 bg-black/20 border-2 border-custom rounded-2xl focus:border-primary focus:outline-none text-sm font-bold shadow-inner file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-xs file:font-black file:bg-primary/10 file:text-primary hover:file:bg-primary/20 transition-all'}),
            'monthly_budget': forms.NumberInput(attrs={'class': 'w-full px-4 py-3 bg-black/20 border-2 border-custom rounded-2xl focus:border-primary focus:outline-none text-xl font-black shadow-inner'}),
            'share_subscriptions': forms.CheckboxInput(attrs={'class': 'w-6 h-6 rounded-lg bg-black/20 border-2 border-custom text-primary focus:ring-primary focus:ring-offset-0 transition-all cursor-pointer'}),
            'show_membership_date': forms.CheckboxInput(attrs={'class': 'w-6 h-6 rounded-lg bg-black/20 border-2 border-custom text-primary focus:ring-primary focus:ring-offset-0 transition-all cursor-pointer'}),
            'show_friend_count': forms.CheckboxInput(attrs={'class': 'w-6 h-6 rounded-lg bg-black/20 border-2 border-custom text-primary focus:ring-primary focus:ring-offset-0 transition-all cursor-pointer'}),
            'show_friend_list': forms.CheckboxInput(attrs={'class': 'w-6 h-6 rounded-lg bg-black/20 border-2 border-custom text-primary focus:ring-primary focus:ring-offset-0 transition-all cursor-pointer'}),
            'stats_visibility': forms.Select(attrs={'class': 'w-full px-4 py-3 bg-black/20 border-2 border-custom rounded-2xl focus:border-primary focus:outline-none text-sm font-bold shadow-inner'})
        }
        
    def clean_profile_picture(self):
        picture = self.cleaned_data.get('profile_picture')
        if picture:
            if picture.size > 2 * 1024 * 1024:
                raise forms.ValidationError("Dosya boyutu 2 MB'dan büyük olamaz.")
        return picture