from django.contrib import admin
from .models import *

class IncidentAdmin(admin.ModelAdmin):
    list_display = ('title', 'station', 'severity', 'resolved', 'created')
    def has_add_permission(self, request): return False      # incidents are reported by station teams only

for m in (Profile, Person, Station, Telemetry, Supply, SupplyRequest, Command): admin.site.register(m)
admin.site.register(Incident, IncidentAdmin)
