import subprocess
import sys
from pathlib import Path

def install_requirements():
    print("Eksik kütüphaneler kontrol ediliyor ve kuruluyor...")
    # Masaüstü uygulaması arayüzü için 'pywebview' eklendi
    packages = ["django", "asgiref", "sqlparse", "tzdata"]
    
    # Çalıştığımız dizini (kurulum.py'nin olduğu klasör) al
    base_dir = Path(__file__).resolve().parent
    python_exe = base_dir / "venv" / "Scripts" / "python.exe"
    
    try:
        subprocess.check_call([str(python_exe), "-m", "pip", "install"] + packages)
        print("\nTüm kütüphaneler başarıyla kuruldu!")
        print("Uygulamayı başlatmak için masaüstündeki 'başlat.vbs' dosyasına çift tıklayabilirsiniz.")
    except Exception as e:
        print(f"Hata oluştu: {e}")
        
    # İşlem bitse de hata da verse ekranın anında kapanmasını engellemek için:
    input("\nÇıkmak için ENTER tuşuna basın...")

if __name__ == "__main__":
    install_requirements()