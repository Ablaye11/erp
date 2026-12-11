from django.urls import path
from . import views

app_name = 'archives'

urlpatterns = [
    path('', views.archive_dashboard, name='dashboard'),
    path('alumni/add/', views.create_alumni_view, name='create_alumni'),
    path('alumni/<int:alumni_id>/', views.alumni_detail_view, name='alumni_detail'),
    path('alumni/<int:alumni_id>/delete/', views.delete_alumni_view, name='delete_alumni'),
    path('alumni/<int:alumni_id>/attestation/', views.alumni_attestation_view, name='alumni_attestation'),
    path('alumni/export/', views.export_alumni_csv, name='export_alumni_csv'),
    path('documents/upload/', views.upload_archive_document, name='upload_document'),
    path('documents/<int:doc_id>/delete/', views.delete_archive_document_view, name='delete_document'),
    path('report-cards/<int:card_id>/delete/', views.delete_report_card_view, name='delete_report_card'),
    path('cloture/', views.year_end_archive_view, name='year_end_archive'),
    path('verifier/<str:code>/', views.verify_document_view, name='verify_document'),
]

