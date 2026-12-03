"""Who may see what: Head Office sees every station, a station account sees only its own."""
from .models import Station

def is_hq(user):
    if user.is_superuser: return True
    p = getattr(user, 'profile', None)
    return bool(p and p.station_id is None)

def scope(user):
    if is_hq(user): return Station.objects.all()
    p = getattr(user, 'profile', None)
    return Station.objects.filter(pk=p.station_id) if p else Station.objects.none()
