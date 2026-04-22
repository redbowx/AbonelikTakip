import os
from celery import Celery
from django.conf import settings

# Django ayarlarını Celery'ye tanıt
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('AbonelikTakip')

# Ayarları 'CELERY' ön ekiyle oku
app.config_from_object('django.conf:settings', namespace='CELERY')

# Tüm uygulamalardaki tasks.py dosyalarını otomatik keşfet
app.autodiscover_tasks()

@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')