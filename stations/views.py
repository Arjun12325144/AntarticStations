import csv, math
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from . import simulator, external
from .access import scope, is_hq
from .models import *

def _counts(qs):
    return (Incident.objects.filter(resolved=False, station__in=qs).count(),
            sum(1 for x in Supply.objects.filter(station__in=qs) if x.low))

@login_required
def dashboard(r):
    qs = scope(r.user); st = list(qs)
    if len(st) == 1 and not is_hq(r.user): return redirect('station', pk=st[0].pk)
    for s in st:
        simulator.advance(s)
        rad, a = (90 + s.latitude) / 40 * 110, math.radians(s.longitude)
        s.px, s.py, s.live_src = round(120 + rad * math.sin(a), 1), round(120 - rad * math.cos(a), 1), bool(external.weather(s))
    kp = external.kp(); oc, lc = _counts(qs)
    return render(r, 'dashboard.html', {'stations': st, 'people': sum(s.personnel for s in st), 'open_count': oc, 'low_count': lc,
                                        'pending': SupplyRequest.objects.filter(status='pending', station__in=qs).count(), 'kp': kp, 'kp_label': external.kp_label(kp), 'events': Command.objects.filter(station__in=qs).select_related('station')[:5]})

@login_required
def station(r, pk):
    s = get_object_or_404(scope(r.user), pk=pk); simulator.advance(s)
    t = list(s.telemetry.order_by('-recorded_at')[:40])[::-1]
    ext = external.weather(s)
    series = {'temp': [x.temperature for x in t], 'power': [x.power_kw for x in t], 'wind': [x.wind_speed for x in t]}
    return render(r, 'station.html', {'s': s, 'series': series, 'ext': ext or {}, 'live_src': bool(ext), 'commands': s.commands.all()[:6],
                                      'actions': Command.ACTIONS, 'people': s.people.all()[:8]})

@login_required
@require_POST
def send_command(r, pk):
    s = get_object_or_404(scope(r.user), pk=pk); a = r.POST.get('action')
    if a in dict(Command.ACTIONS):
        Command.objects.create(station=s, action=a, note=r.POST.get('note', '')[:160], issued_by=r.user.get_username())
        messages.success(r, f'{dict(Command.ACTIONS)[a]} queued for {s.name}.')
    return redirect('station', pk=pk)

def _int(v, lo=0):
    try:
        n = int(v); return n if n >= lo else None
    except (TypeError, ValueError): return None

@login_required
def supplies(r):
    qs = scope(r.user); hq = is_hq(r.user); own = qs.first()
    if r.method == 'POST':
        a = r.POST.get('action')
        if hq and a in ('minimum', 'dispatch', 'reject'):            # Head Office controls
            if a == 'minimum':
                x = Supply.objects.select_related('station').filter(pk=r.POST.get('id')).first(); m = _int(r.POST.get('minimum'))
                if x and m is not None:
                    x.minimum = m; x.save(); messages.success(r, f'Minimum for {x.item} at {x.station.name} set to {m}.')
            else:
                q = SupplyRequest.objects.select_related('supply', 'station').filter(pk=r.POST.get('id'), status='pending').first()
                if q:
                    if a == 'dispatch':
                        q.supply.quantity += q.quantity; q.supply.save(); q.status = 'dispatched'
                        messages.success(r, f'Dispatched {q.quantity} {q.supply.unit} of {q.supply.item} to {q.station.name}.')
                    else:
                        q.status = 'rejected'; messages.success(r, f'Request from {q.station.name} rejected.')
                    q.decided_by = r.user.get_username(); q.save()
        elif not hq and own and a in ('add', 'update', 'request'):   # station teams manage their own stock
            if a == 'add':
                name = r.POST.get('item', '').strip()[:80]; qty = _int(r.POST.get('quantity')); mn = _int(r.POST.get('minimum'))
                if name and qty is not None and mn is not None:
                    Supply.objects.create(station=own, item=name, quantity=qty, minimum=mn, unit=r.POST.get('unit', '').strip()[:20] or 'units')
                    messages.success(r, f'{name} added to {own.name}.')
                else: messages.error(r, 'Fill in item, quantity and minimum with valid numbers.')
            else:
                x = Supply.objects.filter(pk=r.POST.get('id'), station=own).first(); n = _int(r.POST.get('quantity'), 0 if a == 'update' else 1)
                if x and n is not None:
                    if a == 'update':
                        x.quantity = n; x.save(); messages.success(r, f'{x.item} stock updated to {n} {x.unit}.')
                    else:
                        SupplyRequest.objects.create(station=own, supply=x, quantity=n); messages.success(r, f'Resupply request for {x.item} sent to Head Office.')
                else: messages.error(r, 'Enter a valid number for an item at your station.')
        else: messages.error(r, 'That action is not available for your account.')
        return redirect('supplies')
    reqs = list(SupplyRequest.objects.filter(station__in=qs).select_related('station', 'supply')[:15]); reqs.sort(key=lambda x: x.status != 'pending')
    return render(r, 'supplies.html', {'stations': qs.prefetch_related('supplies'), 'reqs': reqs})

@login_required
def people(r):
    return render(r, 'people.html', {'items': Person.objects.filter(station__in=scope(r.user)).select_related('station'), 'stations': scope(r.user).filter(personnel__gt=0)})

@login_required
def incidents(r):
    qs = scope(r.user); hq = is_hq(r.user)
    if r.method == 'POST':
        if r.POST.get('resolve'):
            if hq:
                Incident.objects.filter(pk=r.POST['resolve']).update(resolved=True); messages.success(r, 'Incident resolved.')
            else: messages.error(r, 'Only Head Office can resolve incidents.')
        elif r.POST.get('title'):
            if hq: messages.error(r, 'Head Office cannot log incidents; station teams report them.')
            else:
                Incident.objects.create(station=get_object_or_404(qs, pk=r.POST['station']), title=r.POST['title'][:140], severity=r.POST.get('severity', 'low'))
                messages.success(r, 'Incident logged and sent to Head Office.')
        return redirect('incidents')
    return render(r, 'incidents.html', {'items': Incident.objects.filter(station__in=qs).select_related('station'), 'stations': qs})

@login_required
def export(r, pk):
    s = get_object_or_404(scope(r.user), pk=pk)
    resp = HttpResponse(content_type='text/csv'); resp['Content-Disposition'] = f'attachment; filename="{s.name.replace(" ", "_")}_telemetry.csv"'
    w = csv.writer(resp); w.writerow(['time', 'temp_c', 'wind_kmh', 'power_kw', 'fuel_pct', 'link_mbps'])
    for t in s.telemetry.order_by('recorded_at'): w.writerow([t.recorded_at.isoformat(), t.temperature, t.wind_speed, t.power_kw, t.fuel_pct, t.link_mbps])
    return resp

@login_required
def live(r):
    out = []; qs = scope(r.user)
    for s in qs:
        t = simulator.advance(s); s.refresh_from_db(); e = external.weather(s) or {}
        out.append({'id': s.pk, 'status': s.status, 'status_label': s.get_status_display(), 'temperature': t.temperature, 'wind_speed': t.wind_speed,
                    'power_kw': t.power_kw, 'link_mbps': t.link_mbps, 'fuel_pct': round(t.fuel_pct), 'humidity': e.get('humidity'),
                    'pressure': e.get('pressure'), 'gust': e.get('gust'), 'wind_dir': e.get('dir'), 'cloud': e.get('cloud')})
    oc, lc = _counts(qs); kp = external.kp()
    return JsonResponse({'stations': out, 'time': timezone.localtime().strftime('%H:%M:%S'), 'open_count': oc, 'low_count': lc,
                         'kp': kp if kp is not None else '—'})
