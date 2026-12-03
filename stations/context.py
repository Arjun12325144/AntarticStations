from django.conf import settings
from .access import is_hq, scope

def role(request):
    c = {'demo_hints': getattr(settings, 'DEMO_HINTS', False)}
    u = request.user
    if u.is_authenticated:
        hq = is_hq(u); s = None if hq else scope(u).first()
        c.update(is_hq=hq, role_label='Head Office' if hq else (s.name if s else 'No station'))
    return c
