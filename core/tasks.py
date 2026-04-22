from celery import shared_task
from django.utils import timezone
from django.contrib.auth.models import User
from .models import ReadyPlatform, ReadyPackage, PriceChangeLog, Notification, Subscription
from .services.price_scraper import PriceScraper, NetflixScraper, SpotifyScraper, YouTubeScraper
from decimal import Decimal

from .services.price_scraper import PriceScraper
import requests

@shared_task
def update_all_prices():
    # ... mevcut kodlar ...

@shared_task
def update_currency_rates():
    """Döviz kurlarını günceller ve veritabanına kaydeder."""
    # TRY bazlı kurları al (1 TRY = X Foreign)
    try:
        response = requests.get("https://api.exchangerate-api.com/v4/latest/TRY", timeout=10)
        data = response.json()
        rates = data.get('rates', {})
        
        for code, rate_to_try in rates.items():
            # Bizim veritabanındaki para birimlerini güncelle
            curr = Currency.objects.filter(code=code).first()
            if curr and code not in ['TRY', 'TL']:
                # 1 Foreign = X TRY hesapla
                # rate_to_try: 1 TRY kac USD eder (Örn: 0.029)
                # 1 / 0.029 = 34.48 TL
                new_rate = Decimal(str(1 / rate_to_try)).quantize(Decimal('0.0001'))
                curr.rate = new_rate
                curr.save()
        return "Döviz kurları başarıyla güncellendi."
    except Exception as e:
        return f"Kur güncelleme hatası: {e}"
    platforms = ReadyPlatform.objects.filter(scraping_enabled=True)
    for platform in platforms:
        update_platform_prices.delay(platform.id)
    return f"{platforms.count()} platform için güncelleme başlatıldı."

from .models import ReadyPlatform, ReadyPackage, PriceChangeLog, Notification, Subscription, PriceHistory, Currency
from .services.price_scraper import PriceScraper, NetflixScraper, SpotifyScraper, YouTubeScraper

@shared_task(rate_limit='1/m') # Selenium yigilmasini onlemek icin hız sınırı
def update_platform_prices(platform_id):
    platform = ReadyPlatform.objects.get(id=platform_id)
    packages = platform.packages.filter(is_active=True)
    
    scraper_map = {
        'netflix': NetflixScraper,
        'spotify': SpotifyScraper,
        'youtube': YouTubeScraper
    }
    
    scraper_class = scraper_map.get(platform.name.lower(), PriceScraper)
    scraper = scraper_class()
    
    updated_count = 0
    for package in packages:
        if not package.plan_url or not package.price_selector:
            continue
            
        # HİBRİT YAPI: Önce hafif BS4 ile dene
        new_price = scraper.scrape_with_bs4(package.plan_url, package.price_selector)
        
        # Eğer BS4 başarısız olursa (JavaScript şartsa) Selenium'a geç
        if not new_price:
            new_price = scraper.scrape_with_selenium(package.plan_url, package.price_selector)
            
        if new_price and new_price != package.amount:
            old_price = package.amount
            change_percentage = float(((new_price - old_price) / old_price) * 100)
            
            # 1. Kayıt: Değişim Logu
            PriceChangeLog.objects.create(
                plan=package,
                old_price=old_price,
                new_price=new_price,
                change_percentage=change_percentage
            )
            
            # 2. Kayıt: Yeni PriceHistory Tablosuna Ekle (JSON yerine)
            PriceHistory.objects.create(
                package=package,
                price=new_price
            )
            
            # Paketi ana miktarını güncelle
            package.amount = new_price
            package.last_price_update = timezone.now()
            package.save()
            
            # Bildirim gönder
            create_price_change_notifications.delay(package.id, str(old_price), str(new_price))
            updated_count += 1
            
    platform.last_scraped = timezone.now()
    platform.save()
    return f"{platform.name}: {updated_count} paket güncellendi."

@shared_task
def create_price_change_notifications(package_id, old_price, new_price):
    package = ReadyPackage.objects.get(id=package_id)
    old_p = Decimal(old_price)
    new_p = Decimal(new_price)
    
    # Bu paketi (veya bu platformu) kullanan kullanıcıları bulalım
    # Şimdilik basitlik için platform ismi eşleşen tüm abonelikleri buluyoruz
    affected_users = User.objects.filter(
        subscriptions__platform_name__iexact=package.platform.name,
        subscriptions__package_name__iexact=package.name
    ).distinct()
    
    notif_type = 'PRICE_INCREASE' if new_p > old_p else 'PRICE_DECREASE'
    trend = "arttı" if new_p > old_p else "düştü"
    
    for user in affected_users:
        Notification.objects.create(
            user=user,
            notification_type=notif_type,
            title=f"{package.platform.name} Fiyat Değişikliği",
            message=f"{package.platform.name} {package.name} paketi fiyatı {old_p} TL'den {new_p} TL'ye {trend}!",
            related_plan=package
        )
    return f"{affected_users.count()} kullanıcıya bildirim gönderildi."