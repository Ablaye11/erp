import secrets
from django.conf import settings
from django.db import models


class PointeuseDevice(models.Model):
    """Appareil de pointage (biométrique, RFID, logiciel tiers)."""
    CONNECTION_CHOICES = (
        ('TCP_IP', 'Réseau direct (TCP/IP - ZKTeco / Biométrique)'),
        ('HTTP_WEBHOOK', 'API / Webhook HTTP (Temps réel)'),
        ('FILE_IMPORT', 'Import fichier (CSV / Excel / USB)'),
        ('MANUAL', 'Saisie manuelle'),
    )
    name = models.CharField(max_length=100, verbose_name="Nom de la pointeuse")
    brand = models.CharField(max_length=50, blank=True, default='Générique', verbose_name="Marque / Modèle")
    connection_type = models.CharField(max_length=20, choices=CONNECTION_CHOICES, default='TCP_IP', verbose_name="Mode de connexion")
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name="Adresse IP")
    port = models.PositiveIntegerField(default=4370, verbose_name="Port TCP")
    api_token = models.CharField(max_length=64, unique=True, blank=True, verbose_name="Jeton API (Webhook)")
    is_active = models.BooleanField(default=True, verbose_name="Active")
    last_sync = models.DateTimeField(null=True, blank=True, verbose_name="Dernière synchronisation")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Pointeuse"
        verbose_name_plural = "Pointeuses"

    def save(self, *args, **kwargs):
        if not self.api_token:
            self.api_token = secrets.token_hex(24)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.get_connection_type_display()})"


class AttendanceScheduleRule(models.Model):
    """Règle d'horaire pour détecter automatiquement les retards par rôle."""
    ROLE_CHOICES = (
        ('STUDENT', 'Élève'),
        ('TEACHER', 'Enseignant'),
        ('STAFF', 'Personnel'),
        ('ADMIN', 'Administration'),
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, unique=True, verbose_name="Rôle")
    expected_arrival = models.TimeField(verbose_name="Heure d'arrivée prévue")
    expected_departure = models.TimeField(verbose_name="Heure de départ prévue")
    grace_minutes = models.PositiveSmallIntegerField(default=10, verbose_name="Tolérance (minutes)")

    class Meta:
        verbose_name = "Règle d'horaire"
        verbose_name_plural = "Règles d'horaires"

    def __str__(self):
        return f"{self.get_role_display()} : {self.expected_arrival.strftime('%H:%M')} (±{self.grace_minutes} min)"


class AttendanceLog(models.Model):
    """Enregistrement d'un pointage (élève, professeur ou personnel)."""
    PUNCH_CHOICES = (
        ('IN', 'Entrée'),
        ('OUT', 'Sortie'),
        ('BREAK_OUT', 'Début pause'),
        ('BREAK_IN', 'Fin pause'),
    )
    STATUS_CHOICES = (
        ('PRESENT', 'Présent'),
        ('LATE', 'En retard'),
        ('ABSENT', 'Absent'),
        ('EXCUSED', 'Excusé'),
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='attendance_logs', verbose_name="Utilisateur"
    )
    badge_id = models.CharField(max_length=64, db_index=True, verbose_name="ID Pointeuse / Badge")
    device = models.ForeignKey(
        PointeuseDevice, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='logs', verbose_name="Pointeuse"
    )
    timestamp = models.DateTimeField(db_index=True, verbose_name="Date et heure")
    punch_type = models.CharField(max_length=10, choices=PUNCH_CHOICES, default='IN', verbose_name="Type")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PRESENT', verbose_name="Statut")
    source = models.CharField(max_length=20, choices=PointeuseDevice.CONNECTION_CHOICES, default='MANUAL', verbose_name="Source")
    notes = models.TextField(blank=True, default='', verbose_name="Observations")

    class Meta:
        ordering = ['-timestamp']
        verbose_name = "Pointage"
        verbose_name_plural = "Pointages"

    def __str__(self):
        who = self.user.get_full_name() if self.user else f"Badge #{self.badge_id}"
        return f"{who} - {self.get_punch_type_display()} ({self.timestamp.strftime('%d/%m/%Y %H:%M')})"

