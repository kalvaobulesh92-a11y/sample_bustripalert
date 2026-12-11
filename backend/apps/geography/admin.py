from django.contrib import admin
from apps.geography.models import (
    BusStop,
    City,
    District,
    Landmark,
    Locality,
    LocationAlias,
    LocationApproval,
    LocationDataSource,
    Mandal,
    Route,
    RouteStop,
    State,
    Village,
)

admin.site.register(State)
admin.site.register(District)
admin.site.register(City)
admin.site.register(Mandal)
admin.site.register(Locality)
admin.site.register(Village)
admin.site.register(BusStop)
admin.site.register(Landmark)
admin.site.register(LocationAlias)
admin.site.register(LocationDataSource)
admin.site.register(LocationApproval)
admin.site.register(Route)
admin.site.register(RouteStop)
