from django.urls import path
from . import views

app_name = 'iot'
urlpatterns = [
    path('', views.monitor, name='monitor'),
    path('register/', views.register, name='register'),
    path('<int:pk>/placement/', views.placement, name='placement'),
    path('<int:pk>/remove/', views.remove, name='remove'),
    path('alerts/<int:pk>/acknowledge/', views.acknowledge, name='acknowledge'),
    path('<int:pk>/rotate/', views.rotate, name='rotate'),
    path('<int:pk>/history.csv', views.history, name='history'),
    path('review/<int:pk>/', views.review, name='review'),
    path('leaf/<int:pk>/', views.leaf, name='leaf'),
    path('api/<str:device_id>/readings/', views.ingest, name='ingest'),
    path('<int:pk>/simulate/', views.simulate, name='simulate'),
]
