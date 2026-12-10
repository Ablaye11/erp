from django.urls import path
from . import views

app_name = 'attendance'

urlpatterns = [
    path('', views.attendance_dashboard, name='dashboard'),
    path('devices/', views.device_list_view, name='devices'),
    path('devices/<int:device_id>/sync/', views.device_sync_view, name='device_sync'),
    path('import/', views.import_punches_view, name='import_csv'),
    path('export/', views.export_attendance_csv, name='export_csv'),
    path('api/webhook/', views.webhook_punch_api, name='webhook_api'),
]

