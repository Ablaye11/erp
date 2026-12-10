import csv
import io
from datetime import datetime, timedelta
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import AttendanceLog, AttendanceScheduleRule

User = get_user_model()


def compute_punch_status(user, timestamp, punch_type='IN'):
    """Détermine si un pointage d'entrée est à l'heure ou en retard."""
    if punch_type != 'IN' or not user:
        return 'PRESENT'
    rule = AttendanceScheduleRule.objects.filter(role=user.role).first()
    if not rule:
        return 'PRESENT'
    local_dt = timezone.localtime(timestamp) if timezone.is_aware(timestamp) else timestamp
    limit_dt = datetime.combine(local_dt.date(), rule.expected_arrival) + timedelta(minutes=rule.grace_minutes)
    if local_dt.replace(tzinfo=None) > limit_dt:
        return 'LATE'
    return 'PRESENT'


def record_punch(badge_id, timestamp=None, punch_type='IN', device=None, source='MANUAL', notes=''):
    """Enregistre un pointage et l'associe automatiquement à l'utilisateur via badge_id."""
    if timestamp is None:
        timestamp = timezone.now()
    elif timezone.is_naive(timestamp):
        timestamp = timezone.make_aware(timestamp, timezone.get_current_timezone())

    user = User.objects.filter(badge_id=str(badge_id).strip()).first()
    status = compute_punch_status(user, timestamp, punch_type=punch_type)

    log = AttendanceLog.objects.create(
        user=user,
        badge_id=str(badge_id).strip(),
        device=device,
        timestamp=timestamp,
        punch_type=punch_type,
        status=status,
        source=source,
        notes=notes,
    )

    if status == 'LATE' and user:
        _notify_late_arrival(user, timestamp)

    return log


def _notify_late_arrival(user, timestamp):
    """Notifie le parent (pour un élève) ou le supérieur hiérarchique en cas de retard."""
    from core.models import Notification
    local_time = timezone.localtime(timestamp).strftime('%d/%m/%Y à %H:%M')
    recipient = None
    if user.role == 'STUDENT' and hasattr(user, 'student_profile') and user.student_profile.parent:
        recipient = user.student_profile.parent.user
    elif user.supervisor:
        recipient = user.supervisor

    if recipient:
        Notification.objects.create(
            user=recipient,
            title=f"Retard signalé : {user.get_full_name() or user.username}",
            message=f"{user.get_full_name() or user.username} a pointé en retard le {local_time}.",
            notification_type='ABSENCE',
        )


def import_csv_punches(file_obj, device=None):
    """
    Importe des pointages depuis un fichier CSV.
    Colonnes attendues : badge_id, timestamp (YYYY-MM-DD HH:MM:SS), punch_type (optionnel: IN/OUT).
    """
    decoded = file_obj.read().decode('utf-8-sig', errors='replace')
    reader = csv.DictReader(io.StringIO(decoded))
    created_count = 0
    errors = []

    for idx, row in enumerate(reader, start=2):
        badge_id = (row.get('badge_id') or row.get('id') or '').strip()
        ts_raw = (row.get('timestamp') or row.get('date') or '').strip()
        punch_type = (row.get('punch_type') or 'IN').strip().upper()
        if punch_type not in ('IN', 'OUT', 'BREAK_OUT', 'BREAK_IN'):
            punch_type = 'IN'

        if not badge_id or not ts_raw:
            errors.append(f"Ligne {idx}: badge_id ou timestamp manquant.")
            continue

        parsed_dt = None
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%d/%m/%Y %H:%M:%S', '%d/%m/%Y %H:%M'):
            try:
                parsed_dt = datetime.strptime(ts_raw, fmt)
                break
            except ValueError:
                continue

        if parsed_dt is None:
            errors.append(f"Ligne {idx}: format de date invalide ({ts_raw}).")
            continue

        record_punch(
            badge_id=badge_id,
            timestamp=parsed_dt,
            punch_type=punch_type,
            device=device,
            source='FILE_IMPORT',
        )
        created_count += 1

    if device:
        device.last_sync = timezone.now()
        device.save(update_fields=['last_sync'])

    return created_count, errors


def sync_tcp_device(device):
    """
    Synchronise une pointeuse réseau TCP/IP (protocole ZKTeco via pyzk si installé).
    """
    if not device.ip_address:
        return 0, "Adresse IP manquante sur cette pointeuse."

    try:
        from zk import ZK  # type: ignore
    except ImportError:
        return 0, "Le module 'pyzk' n'est pas installé (pip install pyzk) pour la connexion TCP/IP directe."

    zk = ZK(device.ip_address, port=device.port or 4370, timeout=5)
    conn = None
    created = 0
    try:
        conn = zk.connect()
        attendances = conn.get_attendance() or []
        for att in attendances:
            ts = att.timestamp
            if timezone.is_naive(ts):
                ts = timezone.make_aware(ts, timezone.get_current_timezone())
            exists = AttendanceLog.objects.filter(
                badge_id=str(att.user_id),
                timestamp=ts,
                device=device,
            ).exists()
            if not exists:
                punch_type = 'OUT' if getattr(att, 'punch', 0) == 1 else 'IN'
                record_punch(
                    badge_id=str(att.user_id),
                    timestamp=ts,
                    punch_type=punch_type,
                    device=device,
                    source='TCP_IP',
                )
                created += 1
        device.last_sync = timezone.now()
        device.save(update_fields=['last_sync'])
        return created, None
    except Exception as exc:
        return 0, f"Erreur de connexion TCP/IP ({device.ip_address}:{device.port}) : {exc}"
    finally:
        if conn:
            try:
                conn.disconnect()
            except Exception:
                pass

