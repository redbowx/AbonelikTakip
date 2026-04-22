import requests
import re
import random
import time
import urllib.parse
from decimal import Decimal
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class PriceScraper:
    def __init__(self):
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36'
        ]

    def get_headers(self):
        return {
            'User-Agent': random.choice(self.user_agents),
            'Accept-Language': 'tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7',
        }

    def extract_price(self, text):
        if not text: return None
        # Temizlik: "150,00 TL", "₺ 99.90", "Aylık 45 TL" gibi metinleri ayıkla
        text = text.replace('TL', '').replace('₺', '').replace('TRY', '').strip()
        
        # Sadece rakam, nokta ve virgül kalsın
        text = re.sub(r'[^\d,.]', '', text)
        
        if ',' in text and '.' in text:
            # Örn: 1.250,50 -> noktayı sil, virgülü noktaya çevir
            text = text.replace('.', '').replace(',', '.')
        elif ',' in text:
            # Örn: 150,50 -> 150.50
            if len(text.split(',')[-1]) <= 2: # Virgül kuruş ayıracıysa
                text = text.replace(',', '.')
            else: # Virgül binlik ayıracıysa (nadir ama önlem)
                text = text.replace(',', '')
            
        try:
            # Fiyatın makul olup olmadığını kontrol et (Doğrulama Katmanı)
            price = Decimal(text)
            if price <= 0 or price > 50000: # Bir abonelik 50 bin TL olamaz herhalde
                return None
            return price
        except:
            return None

    def scrape_with_bs4(self, url, selector):
        try:
            time.sleep(random.uniform(2, 4))
            response = requests.get(url, headers=self.get_headers(), timeout=15)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'lxml')
                element = soup.select_one(selector)
                if element:
                    return self.extract_price(element.get_text())
        except Exception as e:
            print(f"BS4 Error ({url}): {e}")
        return None

    def scrape_with_selenium(self, url, selector):
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument(f'user-agent={random.choice(self.user_agents)}')
        
        driver = None
        try:
            driver = webdriver.Chrome(options=options)
            driver.get(url)
            # Elementin yüklenmesini bekle
            element = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, selector[1:])) if selector.startswith('#') else 
                EC.presence_of_element_located((By.CSS_SELECTOR, selector))
            )
            if element:
                return self.extract_price(element.text)
        except Exception as e:
            print(f"Selenium Error ({url}): {e}")
        finally:
            if driver:
                driver.quit()
        return None

class NetflixScraper(PriceScraper):
    def get_prices(self):
        url = "https://www.netflix.com/tr/signup/planform" 
        return self.scrape_with_bs4(url, ".planGrid__planLabel")

class SpotifyScraper(PriceScraper):
    def get_prices(self):
        url = "https://www.spotify.com/tr/premium/"
        return self.scrape_with_bs4(url, ".pricing-value")

class AmazonScraper(PriceScraper):
    def get_prices(self):
        url = "https://www.amazon.com.tr/prime"
        return self.scrape_with_bs4(url, ".price-large")

class GoogleAIScraper(PriceScraper):
    def research_platform(self, platform_name):
        """Google AI Overviews ve sonuçlarını daha hassas tarar."""
        options = Options()
        options.add_argument('--headless')
        options.add_argument(f'user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36')
        
        driver = None
        results = []
        try:
            driver = webdriver.Chrome(options=options)
            query = f"{platform_name} abonelik paketleri ve fiyatları"
            driver.get(f"https://www.google.com/search?q={urllib.parse.quote(query)}")
            time.sleep(random.uniform(4, 6))
            
            # Sayfa metnini tara
            body_text = driver.find_element(By.TAG_NAME, "body").text
            
            # Paket isimleri ve fiyatları eşleştirmeye çalış (Gelişmiş Regex)
            # Örnek: "Premium: 149.99 TL", "Aile Planı 200 TL"
            patterns = [
                r"([A-Za-zÇĞİÖŞÜçğiöşü\s]{3,30})[:\-\s]+(\d+(?:[\.,]\d+)?)\s?(?:TL|TRY|₺)",
                r"(\d+(?:[\.,]\d+)?)\s?(?:TL|TRY|₺)[:\-\s]+([A-Za-zÇĞİÖŞÜçğiöşü\s]{3,30})"
            ]
            
            temp_results = {}
            for pattern in patterns:
                matches = re.findall(pattern, body_text)
                for match in matches:
                    if len(match) == 2:
                        # Hangi tarafın isim hangi tarafın fiyat olduğunu anla
                        if re.match(r'\d', str(match[1])): # match[1] fiyat ise
                            name, price_str = match[0].strip(), match[1]
                        else:
                            name, price_str = match[1].strip(), match[0]
                        
                        price = self.extract_price(price_str)
                        if price and len(name) > 2:
                            clean_name = name.split('\n')[0].capitalize()
                            # Bazı gürültü kelimeleri engelle
                            if clean_name not in ['Hakkında', 'Daha fazla', 'Sonuçlar']:
                                temp_results[clean_name] = {
                                    'name': clean_name,
                                    'price': price,
                                    'period': 'monthly'
                                }
            
            return list(temp_results.values())
        except Exception as e:
            print(f"AI Research Error: {e}")
        finally:
            if driver:
                driver.quit()
        return results
