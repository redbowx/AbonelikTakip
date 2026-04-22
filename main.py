import os
import sys
import time
import socket
import subprocess
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

# Küresel değişkenler (yeniden başlatma için)
server_process = None
base_dir = Path(__file__).resolve().parent

def wait_for_port(port, host='127.0.0.1', timeout=15.0):
    """Django sunucusunun belirtilen portta ayağa kalkmasını bekler."""
    start_time = time.time()
    while True:
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
            time.sleep(0.5)
            if time.time() - start_time > timeout:
                return False

def run_django():
    """Django sunucusunu arka planda, komut penceresi açmadan başlatır."""
    global server_process
    python_exe = base_dir / "venv" / "Scripts" / "python.exe"
    manage_py = base_dir / "manage.py"
    
    # Log dosyasını ayarla
    log_file = base_dir / "server_error.log"
    with open(log_file, "a") as f:
        f.write(f"\n--- Sunucu Başlatılıyor: {time.ctime()} ---\n")

    # Windows'ta siyah konsol penceresinin açılmasını engeller
    creationflags = 0x08000000 if os.name == 'nt' else 0
    
    log_file_obj = open(log_file, "a")
    server_process = subprocess.Popen(
        [str(python_exe), str(manage_py), "runserver", "127.0.0.1:8000", "--noreload"],
        stdout=log_file_obj,
        stderr=log_file_obj,
        creationflags=creationflags
    )
    return server_process

def open_browser():
    webbrowser.open('http://127.0.0.1:8000')

def restart_server(status_label):
    """Sunucuyu durdurup yeniden başlatır."""
    global server_process
    try:
        status_label.config(text="🔄 Yeniden Başlatılıyor...", foreground="#F59E0B")
        status_label.update()
        
        # 1. Mevcut sunucuyu durdur
        if server_process:
            server_process.terminate()
            server_process.wait()
        
        # 2. Yeni sunucuyu başlat
        run_django()
        
        # 3. Portun açılmasını bekle ve tarayıcıyı aç
        if wait_for_port(8000):
            open_browser()
            status_label.config(text="✔️ Sistem Yeniden Başlatıldı", foreground="#10B981")
        else:
            status_label.config(text="❌ Başlatma Hatası!", foreground="#EF4444")
            messagebox.showerror("Hata", "Sunucu yeniden başlatılamadı.")
            
    except Exception as e:
        messagebox.showerror("Hata", f"Yeniden başlatma sırasında bir hata oluştu: {e}")

def main():
    global server_process
    
    # 1. Django sunucusunu ilk kez başlat
    try:
        run_django()
    except Exception as e:
        print(f"Hata: {e}")
        return
    
    # 2. Sunucunun yanıt vermesini bekle (60 saniyeye çıkardık)
    if wait_for_port(8000, timeout=60.0):
        open_browser()
    else:
        if server_process: server_process.terminate()
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Hata", "Django sunucusu başlatılamadı (Zaman aşımı). Lütfen server_error.log dosyasını kontrol edin.")
        root.destroy()
        return

    # 4. Kontrol Penceresi (Tkinter)
    root = tk.Tk()
    root.title("Abonelik Takip - Kontrol Paneli")
    root.geometry("500x220")
    root.resizable(False, False)
    
    # Pencere kapatıldığında sunucuyu da durdur
    def on_closing():
        if messagebox.askokcancel("Çıkış", "Sunucuyu kapatmak istiyor musunuz?"):
            if server_process: server_process.terminate()
            root.destroy()
            sys.exit()
        
    root.protocol("WM_DELETE_WINDOW", on_closing)
    
    # Stil
    style = ttk.Style()
    style.configure("TLabel", font=("Segoe UI", 11))
    style.configure("TButton", font=("Segoe UI", 10, "bold"))
    style.configure("Restart.TButton", foreground="#F59E0B")

    main_frame = ttk.Frame(root, padding="20")
    main_frame.pack(fill=tk.BOTH, expand=True)

    status_lbl = ttk.Label(main_frame, text="✔️ Abonelik Takip Sistemi Aktif", foreground="#10B981", font=("Segoe UI", 14, "bold"))
    status_lbl.pack(pady=(0, 10))
    
    ttk.Label(main_frame, text="Sunucu 127.0.0.1:8000 portunda çalışıyor.").pack()
    
    btn_frame = ttk.Frame(main_frame)
    btn_frame.pack(pady=20)

    ttk.Button(btn_frame, text="Tarayıcıda Aç", command=open_browser).pack(side=tk.LEFT, padx=5)
    
    # YENİDEN BAŞLAT BUTONU
    ttk.Button(btn_frame, text="Sunucuyu Y. Başlat", 
               command=lambda: restart_server(status_lbl)).pack(side=tk.LEFT, padx=5)
               
    ttk.Button(btn_frame, text="Durdur & Çık", command=on_closing).pack(side=tk.LEFT, padx=5)

    ttk.Label(main_frame, text="Bu pencereyi kapattığınızda sistem çevrimdışı olur.", 
              font=("Segoe UI", 8), foreground="gray").pack()
    
    root.mainloop()

if __name__ == '__main__':
    main()