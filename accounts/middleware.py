from django.utils import timezone
from .models import Profile

class LastActivityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Sadece her 1 dakikada bir güncelleme yapalım ki DB yorulmasın
            last_activity = request.session.get('last_activity_update')
            now = timezone.now()
            
            if not last_activity or (now - timezone.datetime.fromisoformat(last_activity)).total_seconds() > 60:
                Profile.objects.filter(user=request.user).update(last_activity=now)
                request.session['last_activity_update'] = now.isoformat()
        
        response = self.get_response(request)
        return response
