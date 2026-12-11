import csv
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import AlumniRecord, ArchivedReportCard, SchoolArchiveDocument


def _get_active_role(user):
    return {'ADMIN': 'admin', 'TEACHER': 'prof', 'STUDENT': 'eleve', 'PARENT': 'parent'}.get(user.role, 'admin')


def _can_manage_archives(user):
    return (
        user.is_superuser
        or user.role == 'ADMIN'
        or (user.staff_position is not None and user.staff_position.can_manage_archives)
    )


@login_required
def archive_dashboard(request):
    """Tableau de bord des archives (réservé aux profils autorisés)."""
    if not _can_manage_archives(request.user):
        messages.error(request, "Accès refusé : vous n'avez pas les droits pour consulter les archives.")
        return redirect('/')
    q = request.GET.get('q', '').strip()
    year_filter = request.GET.get('year', '').strip()
    category_filter = request.GET.get('category', '').strip()

    alumni_qs = AlumniRecord.objects.all()
    docs_qs = SchoolArchiveDocument.objects.all()

    if q:
        alumni_qs = alumni_qs.filter(
            Q(student_name__icontains=q)
            | Q(registration_number__icontains=q)
            | Q(last_class__icontains=q)
        )
        docs_qs = docs_qs.filter(
            Q(title__icontains=q)
            | Q(reference_code__icontains=q)
            | Q(notes__icontains=q)
        )
    if year_filter:
        alumni_qs = alumni_qs.filter(exit_year__icontains=year_filter)
        docs_qs = docs_qs.filter(academic_year__icontains=year_filter)
    if category_filter:
        docs_qs = docs_qs.filter(category=category_filter)

    alumni_paginator = Paginator(alumni_qs, 20)
    alumni_page = alumni_paginator.get_page(request.GET.get('page'))
    docs_paginator = Paginator(docs_qs, 15)
    docs_page = docs_paginator.get_page(request.GET.get('doc_page'))

    current_students = []
    if q:
        from accounts.models import StudentProfile
        current_students = StudentProfile.objects.select_related('user', 'class_room').filter(
            Q(registration_number__icontains=q)
            | Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(user__username__icontains=q)
            | Q(class_room__name__icontains=q)
        )[:20]

    return render(request, 'archives/dashboard.html', {
        'alumni_list': alumni_page,
        'alumni_page': alumni_page,
        'documents': docs_page,
        'docs_page': docs_page,
        'current_students': current_students,
        'q': q,
        'year_filter': year_filter,
        'category_filter': category_filter,
        'total_alumni': AlumniRecord.objects.count(),
        'total_docs': SchoolArchiveDocument.objects.count(),
        'active_role': _get_active_role(request.user),
    })


@login_required
def alumni_detail_view(request, alumni_id):
    """Affiche le dossier complet d'un ancien élève et ses bulletins archivés."""
    alumni = get_object_or_404(AlumniRecord, id=alumni_id)
    if request.method == 'POST':
        ArchivedReportCard.objects.create(
            alumni=alumni,
            academic_year=request.POST.get('academic_year', '').strip(),
            class_name=request.POST.get('class_name', '').strip(),
            term=request.POST.get('term', '').strip(),
            average=request.POST.get('average') or None,
            rank=request.POST.get('rank', '').strip(),
            appreciation=request.POST.get('appreciation', '').strip(),
            pdf_file=request.FILES.get('pdf_file'),
        )
        messages.success(request, "Bulletin archivé ajouté au dossier.")
        return redirect('archives:alumni_detail', alumni_id=alumni.id)

    return render(request, 'archives/alumni_detail.html', {
        'alumni': alumni,
        'report_cards': alumni.report_cards.all(),
        'active_role': _get_active_role(request.user),
    })


@login_required
@require_POST
def create_alumni_view(request):
    """Ajoute un dossier d'ancien élève aux archives."""
    student_name = request.POST.get('student_name', '').strip()
    registration_number = request.POST.get('registration_number', '').strip()
    exit_year = request.POST.get('exit_year', '').strip()
    last_class = request.POST.get('last_class', '').strip()

    if not all([student_name, registration_number, exit_year, last_class]):
        messages.error(request, "Veuillez remplir tous les champs obligatoires.")
        return redirect('archives:dashboard')

    if AlumniRecord.objects.filter(registration_number=registration_number).exists():
        messages.error(request, f"Un dossier avec le matricule {registration_number} existe déjà.")
        return redirect('archives:dashboard')

    AlumniRecord.objects.create(
        student_name=student_name,
        registration_number=registration_number,
        entry_year=request.POST.get('entry_year', '').strip(),
        exit_year=exit_year,
        last_class=last_class,
        final_decision=request.POST.get('final_decision', 'GRADUATED'),
        notes=request.POST.get('notes', '').strip(),
        archived_by=request.user,
    )
    messages.success(request, f"Dossier de {student_name} archivé avec succès.")
    return redirect('archives:dashboard')


@login_required
@require_POST
def upload_archive_document(request):
    """Archive un document de l'établissement."""
    title = request.POST.get('title', '').strip()
    file_obj = request.FILES.get('file')
    if not title or not file_obj:
        messages.error(request, "Titre et fichier requis.")
        return redirect('archives:dashboard')

    SchoolArchiveDocument.objects.create(
        title=title,
        category=request.POST.get('category', 'ADMIN'),
        academic_year=request.POST.get('academic_year', '').strip(),
        file=file_obj,
        notes=request.POST.get('notes', '').strip(),
        archived_by=request.user,
    )
    messages.success(request, f"Document '{title}' archivé.")
    return redirect('archives:dashboard')


@login_required
def export_alumni_csv(request):
    """Exporte la liste des anciens élèves au format CSV."""
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="anciens_eleves_archives.csv"'
    writer = csv.writer(response)
    writer.writerow(['Matricule', 'Nom Complet', 'Année Entrée', 'Année Sortie', 'Dernière Classe', 'Décision', 'Code Vérification'])
    for a in AlumniRecord.objects.all():
        writer.writerow([
            a.registration_number,
            a.student_name,
            a.entry_year,
            a.exit_year,
            a.last_class,
            a.get_final_decision_display(),
            a.verification_code,
        ])
    return response


@login_required
def alumni_attestation_view(request, alumni_id):
    """Affiche une attestation imprimable avec code de vérification pour un ancien élève."""
    if not _can_manage_archives(request.user):
        messages.error(request, "Accès refusé.")
        return redirect('/')
    alumni = get_object_or_404(AlumniRecord, id=alumni_id)
    verify_url = request.build_absolute_uri(f"/archives/verifier/{alumni.verification_code}/")
    return render(request, 'archives/alumni_attestation.html', {
        'alumni': alumni,
        'report_cards': alumni.report_cards.all(),
        'verify_url': verify_url,
    })


def verify_document_view(request, code):
    """Page publique de vérification d'authenticité d'un document ou dossier (via QR Code)."""
    alumni = AlumniRecord.objects.filter(verification_code=code).first()
    doc = SchoolArchiveDocument.objects.filter(reference_code=code).first()
    return render(request, 'archives/verify.html', {
        'code': code,
        'alumni': alumni,
        'document': doc,
        'is_valid': bool(alumni or doc),
    })


@login_required
@require_POST
def year_end_archive_view(request):
    """Clôture d'année : archive en lot les élèves d'une classe vers AlumniRecord."""
    if not _can_manage_archives(request.user):
        messages.error(request, "Accès refusé.")
        return redirect('/')
    from accounts.models import StudentProfile
    exit_year = request.POST.get('exit_year', '').strip()
    class_name = request.POST.get('class_name', '').strip()
    if not exit_year or not class_name:
        messages.error(request, "Année de sortie et nom de classe requis.")
        return redirect('archives:dashboard')

    students = StudentProfile.objects.filter(class_room__name=class_name).select_related('user', 'class_room')
    archived_count = 0
    for st in students:
        if not AlumniRecord.objects.filter(registration_number=st.registration_number).exists():
            AlumniRecord.objects.create(
                student_name=st.user.get_full_name() or st.user.username,
                registration_number=st.registration_number,
                birth_date=st.birth_date,
                birth_place=st.birth_place,
                exit_year=exit_year,
                last_class=class_name,
                final_decision='GRADUATED',
                archived_by=request.user,
            )
            archived_count += 1

    messages.success(request, f"Clôture terminée : {archived_count} élève(s) de {class_name} archivé(s).")
    return redirect('archives:dashboard')


@login_required
@require_POST
def delete_alumni_view(request, alumni_id):
    """Supprime un dossier d'ancien élève."""
    if not _can_manage_archives(request.user):
        messages.error(request, "Accès refusé.")
        return redirect('/')
    alumni = get_object_or_404(AlumniRecord, id=alumni_id)
    name = alumni.student_name
    alumni.delete()
    messages.success(request, f"Dossier de {name} supprimé.")
    return redirect('archives:dashboard')


@login_required
@require_POST
def delete_archive_document_view(request, doc_id):
    """Supprime un document archivé."""
    if not _can_manage_archives(request.user):
        messages.error(request, "Accès refusé.")
        return redirect('/')
    doc = get_object_or_404(SchoolArchiveDocument, id=doc_id)
    title = doc.title
    doc.delete()
    messages.success(request, f"Document '{title}' supprimé.")
    return redirect('archives:dashboard')


@login_required
@require_POST
def delete_report_card_view(request, card_id):
    """Supprime un bulletin archivé."""
    if not _can_manage_archives(request.user):
        messages.error(request, "Accès refusé.")
        return redirect('/')
    card = get_object_or_404(ArchivedReportCard, id=card_id)
    alumni_id = card.alumni_id
    card.delete()
    messages.success(request, "Bulletin archivé supprimé.")
    return redirect('archives:alumni_detail', alumni_id=alumni_id)

