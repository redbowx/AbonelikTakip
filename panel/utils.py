from .models import SystemLog

def log_event(message, level='INFO', user=None, ip_address=None, detail=None):
    SystemLog.objects.create(
        level=level,
        message=message,
        user=user,
        ip_address=ip_address,
        detail=detail
    )
