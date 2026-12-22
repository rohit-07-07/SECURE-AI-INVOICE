from django.urls import path
from ledger.views import index, api

urlpatterns = [path("", index), path("api/<slug:action>", api)]
