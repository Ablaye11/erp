import csv
import json
from datetime import datetime
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import AttendanceLog, AttendanceScheduleRule, PointeuseDevice
from .services import import_csv_punches, record_punch, sync_tcp_device


def _get_active_role(user):
    return {'ADMIN': 'admin', 'TEACHER': 'prof', 'STUDENT': 'eleve', 'PARENT': 'parent'}.get(user.role, 'admin')


def _can_view_all_attendance(user):
    return (
        user.is_superuser
        or user.role == 'ADMIN'
        or (user.staff_position is not None and user.staff_position.can_view_all_attendance)
    )


@login_required
def attendance_dashboard(request):
    """Tableau de bord des présences (filtré selon le rôle et la hiérarchie)."""
    can_manage = _can_view_all_attendance(request.user)

    if request.method == 'POST':
        action = request.POST.get('action')
        if not can_manage:
            messages.error(request, "Accès refusé : vous n'avez pas la permission d'effectuer cette action.")
            return redirect('attendance:dashboard')

        if action == 'manual_punch':
            badge_id = request.POST.get('badge_id', '').strip()
            user_id = request.POST.get('user_id', '').strip()
            punch_type = request.POST.get('punch_type', 'IN')
            notes = request.POST.get('notes', '').strip()
            if not badge_id and user_id:
                User = get_user_model()
                target_user = User.objects.filter(id=user_id).first()
                if target_user:
                    badge_id = target_user.badge_id or f"USR-{target_user.id}"
                    if not target_user.badge_id:
                        target_user.badge_id = badge_id
                        target_user.save(update_fields=['badge_id'])
            if badge_id:
                record_punch(badge_id=badge_id, punch_type=punch_type, source='MANUAL', notes=notes)
                messages.success(request, f"Pointage enregistré pour le badge #{badge_id}.")
            else:
                messages.error(request, "Veuillez saisir un ID de badge ou sélectionner un utilisateur.")
            return redirect('attendance:dashboard')

        if action == 'map_badge':
            badge_id = request.POST.get('badge_id', '').strip()
            user_id = request.POST.get('user_id', '').strip()
            if badge_id and user_id:
                User = get_user_model()
                target_user = get_object_or_404(User, id=user_id)
                target_user.badge_id = badge_id
                target_user.save(update_fields=['badge_id'])
                updated = AttendanceLog.objects.filter(badge_id=badge_id, user__isnull=True).update(user=target_user)
                messages.success(request, f"Badge #{badge_id} associé à {target_user.get_full_name() or target_user.username} ({updated} pointage(s) mis à jour).")
            else:
                messages.error(request, "Veuillez sélectionner un badge et un utilisateur.")
            return redirect('attendance:dashboard')

    role_filter = request.GET.get('role', '')
    date_filter = request.GET.get('date', timezone.localdate().isoformat())
    status_filter = request.GET.get('status', '')
    punch_type_filter = request.GET.get('punch_type', '')
    q = request.GET.get('q', '').strip()

    logs = AttendanceLog.objects.select_related('user', 'device')
    if not can_manage:
        if request.user.subordinates.exists():
            logs = logs.filter(Q(user=request.user) | Q(user__supervisor=request.user))
        elif request.user.role == 'PARENT':
            logs = logs.filter(user__student_profile__parent__user=request.user)
        else:
            logs = logs.filter(user=request.user)

    if date_filter:
        logs = logs.filter(timestamp__date=date_filter)
    if role_filter and can_manage:
        logs = logs.filter(user__role=role_filter)
    if status_filter:
        logs = logs.filter(status=status_filter)
    if punch_type_filter:
        logs = logs.filter(punch_type=punch_type_filter)
    if q:
        logs = logs.filter(
            Q(badge_id__icontains=q)
            | Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(user__username__icontains=q)
        )

    total_today = logs.count()
    late_today = logs.filter(status='LATE').count()
    unmapped_count = logs.filter(user__isnull=True).count() if can_manage else 0

    paginator = Paginator(logs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    User = get_user_model()
    users_list = User.objects.filter(is_active=True).order_by('first_name', 'last_name', 'username') if can_manage else User.objects.none()
    unmapped_badges = (
        AttendanceLog.objects.filter(user__isnull=True).values_list('badge_id', flat=True).distinct()[:50]
        if can_manage else []
    )

    context = {
        'logs': page_obj,
        'page_obj': page_obj,
        'devices': PointeuseDevice.objects.all() if can_manage else PointeuseDevice.objects.none(),
        'rules': AttendanceScheduleRule.objects.all(),
        'users_list': users_list,
        'unmapped_badges': unmapped_badges,
        'role_filter': role_filter,
        'date_filter': date_filter,
        'status_filter': status_filter,
        'punch_type_filter': punch_type_filter,
        'q': q,
        'can_manage': can_manage,
        'active_role': _get_active_role(request.user),
        'total_today': total_today,
        'late_today': late_today,
        'unmapped_count': unmapped_count,
    }
    return render(request, 'attendance/dashboard.html', context)


@login_required
def device_list_view(request):
    """Gestion des pointeuses (TCP/IP, Webhook, Import fichier)."""
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        brand = request.POST.get('brand', 'Générique').strip()
        connection_type = request.POST.get('connection_type', 'TCP_IP')
        ip_address = request.POST.get('ip_address') or None
        port = int(request.POST.get('port') or 4370)
        if name:
            PointeuseDevice.objects.create(
                name=name,
                brand=brand,
                connection_type=connection_type,
                ip_address=ip_address,
                port=port,
            )
            messages.success(request, f"Pointeuse '{name}' ajoutée.")
        return redirect('attendance:devices')

    return render(request, 'attendance/devices.html', {
        'devices': PointeuseDevice.objects.all(),
        'active_role': _get_active_role(request.user),
    })


@login_required
@require_POST
def device_sync_view(request, device_id):
    """Déclenche la synchronisation TCP/IP d'une pointeuse."""
    device = get_object_or_404(PointeuseDevice, id=device_id)
    created, err = sync_tcp_device(device)
    if err:
        messages.error(request, err)
    else:
        messages.success(request, f"Synchronisation terminée : {created} nouveau(x) pointage(s).")
    return redirect('attendance:devices')


@login_required
@require_POST
def device_toggle_view(request, device_id):
    """Active ou désactive une pointeuse."""
    device = get_object_or_404(PointeuseDevice, id=device_id)
    device.is_active = not device.is_active
    device.save(update_fields=['is_active'])
    state = "activée" if device.is_active else "désactivée"
    messages.success(request, f"Pointeuse '{device.name}' {state}.")
    return redirect('attendance:devices')


@login_required
@require_POST
def device_delete_view(request, device_id):
    """Supprime une pointeuse."""
    device = get_object_or_404(PointeuseDevice, id=device_id)
    name = device.name
    device.delete()
    messages.success(request, f"Pointeuse '{name}' supprimée.")
    return redirect('attendance:devices')


@login_required
@require_POST
def import_punches_view(request):
    """Importe un fichier CSV de pointages."""
    csv_file = request.FILES.get('csv_file')
    device_id = request.POST.get('device_id') or None
    device = PointeuseDevice.objects.filter(id=device_id).first() if device_id else None

    if not csv_file:
        messages.error(request, "Veuillez sélectionner un fichier CSV.")
        return redirect('attendance:dashboard')

    created, errors = import_csv_punches(csv_file, device=device)
    messages.success(request, f"{created} pointage(s) importé(s) avec succès.")
    if errors:
        messages.warning(request, f"{len(errors)} ligne(s) ignorée(s) : {errors[0]}")
    return redirect('attendance:dashboard')


@login_required
def export_attendance_csv(request):
    """Exporte les pointages filtrés au format CSV."""
    date_filter = request.GET.get('date', '')
    role_filter = request.GET.get('role', '')

    logs = AttendanceLog.objects.select_related('user', 'device')
    if date_filter:
        logs = logs.filter(timestamp__date=date_filter)
    if role_filter:
        logs = logs.filter(user__role=role_filter)

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="presences_export.csv"'
    writer = csv.writer(response)
    writer.writerow(['Date/Heure', 'Badge ID', 'Nom Complet', 'Rôle', 'Type', 'Statut', 'Source', 'Pointeuse'])

    for log in logs:
        writer.writerow([
            timezone.localtime(log.timestamp).strftime('%Y-%m-%d %H:%M:%S'),
            log.badge_id,
            log.user.get_full_name() if log.user else 'Non associé',
            log.user.get_role_display() if log.user else '-',
            log.get_punch_type_display(),
            log.get_status_display(),
            log.get_source_display(),
            log.device.name if log.device else 'Manuel',
        ])
    return response


@csrf_exempt
@require_POST
def webhook_punch_api(request):
    """
    Endpoint HTTP Webhook pour recevoir les pointages en temps réel.
    Header: X-Device-Token: <api_token>
    Body JSON: {"badge_id": "102", "timestamp": "2026-12-10 08:05:00", "punch_type": "IN"}
    """
    token = request.headers.get('X-Device-Token') or request.GET.get('token', '')
    device = PointeuseDevice.objects.filter(api_token=token, is_active=True).first()
    if not device:
        return JsonResponse({'error': 'Jeton API invalide ou pointeuse inactive.'}, status=401)

    try:
        payload = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'error': 'JSON invalide.'}, status=400)

    badge_id = str(payload.get('badge_id', '')).strip()
    if not badge_id:
        return JsonResponse({'error': 'badge_id requis.'}, status=400)

    ts_raw = payload.get('timestamp')
    ts = None
    if ts_raw:
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M'):
            try:
                ts = datetime.strptime(ts_raw, fmt)
                break
            except ValueError:
                continue

    punch_type = str(payload.get('punch_type', 'IN')).upper()
    if punch_type not in ('IN', 'OUT', 'BREAK_OUT', 'BREAK_IN'):
        punch_type = 'IN'

    log = record_punch(
        badge_id=badge_id,
        timestamp=ts,
        punch_type=punch_type,
        device=device,
        source='HTTP_WEBHOOK',
    )
    device.last_sync = timezone.now()
    device.save(update_fields=['last_sync'])

    return JsonResponse({
        'status': 'ok',
        'log_id': log.id,
        'punch_status': log.status,
        'user': log.user.get_full_name() if log.user else None,
    }, status=201)

