import csv
import json
from datetime import datetime
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import AttendanceLog, AttendanceScheduleRule, PointeuseDevice
from .services import import_csv_punches, record_punch, sync_tcp_device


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

    if request.method == 'POST' and request.POST.get('action') == 'manual_punch':
        if not can_manage:
            messages.error(request, "Accès refusé : vous n'avez pas la permission d'enregistrer un pointage manuel.")
            return redirect('attendance:dashboard')
        badge_id = request.POST.get('badge_id', '').strip()
        punch_type = request.POST.get('punch_type', 'IN')
        notes = request.POST.get('notes', '').strip()
        if badge_id:
            record_punch(badge_id=badge_id, punch_type=punch_type, source='MANUAL', notes=notes)
            messages.success(request, f"Pointage enregistré pour le badge #{badge_id}.")
        else:
            messages.error(request, "Veuillez saisir un ID de badge.")
        return redirect('attendance:dashboard')

    role_filter = request.GET.get('role', '')
    date_filter = request.GET.get('date', timezone.localdate().isoformat())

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

    context = {
        'logs': logs[:200],
        'devices': PointeuseDevice.objects.all() if can_manage else PointeuseDevice.objects.none(),
        'rules': AttendanceScheduleRule.objects.all(),
        'role_filter': role_filter,
        'date_filter': date_filter,
        'can_manage': can_manage,
        'total_today': logs.count(),
        'late_today': logs.filter(status='LATE').count(),
        'unmapped_count': logs.filter(user__isnull=True).count() if can_manage else 0,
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

