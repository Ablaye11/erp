import uuid
from django.conf import settings
from django.db import models


class SchoolArchiveDocument(models.Model):
    """Archives documentaires de l'établissement (administratif, pédagogique, financier)."""
    CATEGORY_CHOICES = (
        ('ADMIN', 'Administratif'),
        ('PEDAGOGIC', 'Pédagogique'),
        ('FINANCIAL', 'Financier / Comptable'),
        ('HR', 'Ressources Humaines'),
        ('LEGAL', 'Juridique / Officiel'),
        ('OTHER', 'Autre'),
    )
    title = models.CharField(max_length=200, verbose_name="Titre du document")
    reference_code = models.CharField(max_length=64, unique=True, blank=True, verbose_name="Référence archive")
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='ADMIN', verbose_name="Catégorie")
    academic_year = models.CharField(max_length=20, blank=True, default='', verbose_name="Année scolaire")
    file = models.FileField(upload_to='archives/documents/', verbose_name="Fichier")
    notes = models.TextField(blank=True, default='', verbose_name="Description / Notes")
    archived_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='archived_documents', verbose_name="Archivé par"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Document d'archive"
        verbose_name_plural = "Documents d'archives"

    def save(self, *args, **kwargs):
        if not self.reference_code:
            self.reference_code = f"ARC-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.reference_code}] {self.title}"


class AlumniRecord(models.Model):
    """Dossier archivé d'un ancien élève."""
    DECISION_CHOICES = (
        ('GRADUATED', 'Diplômé / Admis'),
        ('TRANSFERRED', 'Transféré'),
        ('LEFT', 'Départ volontaire'),
        ('EXCLUDED', 'Exclu'),
    )
    student_name = models.CharField(max_length=150, db_index=True, verbose_name="Nom complet de l'élève")
    registration_number = models.CharField(max_length=50, unique=True, db_index=True, verbose_name="Matricule")
    birth_date = models.DateField(null=True, blank=True, verbose_name="Date de naissance")
    birth_place = models.CharField(max_length=100, blank=True, default='', verbose_name="Lieu de naissance")
    entry_year = models.CharField(max_length=20, blank=True, default='', verbose_name="Année d'entrée")
    exit_year = models.CharField(max_length=20, db_index=True, verbose_name="Année de sortie")
    last_class = models.CharField(max_length=80, db_index=True, verbose_name="Dernière classe")
    final_decision = models.CharField(max_length=20, choices=DECISION_CHOICES, default='GRADUATED', verbose_name="Décision finale")
    verification_code = models.CharField(max_length=32, unique=True, blank=True, verbose_name="Code de vérification")
    notes = models.TextField(blank=True, default='', verbose_name="Observations")
    archived_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='archived_alumni', verbose_name="Archivé par"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-exit_year', 'student_name']
        verbose_name = "Dossier Ancien Élève"
        verbose_name_plural = "Dossiers Anciens Élèves"

    def save(self, *args, **kwargs):
        if not self.verification_code:
            self.verification_code = uuid.uuid4().hex[:12].upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student_name} ({self.registration_number}) - {self.last_class} ({self.exit_year})"


class ArchivedReportCard(models.Model):
    """Bulletin ou relevé archivé d'un ancien élève."""
    alumni = models.ForeignKey(AlumniRecord, on_delete=models.CASCADE, related_name='report_cards', verbose_name="Ancien élève")
    academic_year = models.CharField(max_length=20, verbose_name="Année scolaire")
    class_name = models.CharField(max_length=80, verbose_name="Classe")
    term = models.CharField(max_length=50, verbose_name="Trimestre / Semestre")
    average = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, verbose_name="Moyenne générale")
    rank = models.CharField(max_length=20, blank=True, default='', verbose_name="Rang")
    appreciation = models.TextField(blank=True, default='', verbose_name="Appréciation")
    pdf_file = models.FileField(upload_to='archives/bulletins/', null=True, blank=True, verbose_name="Bulletin PDF")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-academic_year', 'term']
        verbose_name = "Bulletin Archivé"
        verbose_name_plural = "Bulletins Archivés"

    def __str__(self):
        return f"{self.alumni.student_name} - {self.class_name} ({self.academic_year} / {self.term})"

