from django.db import models
from django.contrib.auth.models import AbstractUser

class User(AbstractUser):
    ROLE_CHOICES = (
        ('ADMIN', 'Administration'),
        ('TEACHER', 'Enseignant'),
        ('STUDENT', 'Élève'),
        ('PARENT', 'Parent'),
        ('STAFF', 'Personnel'),
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='ADMIN')
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True, verbose_name="Photo de profil")
    badge_id = models.CharField(
        max_length=64, unique=True, null=True, blank=True,
        verbose_name="ID Pointeuse / Badge",
        help_text="Identifiant unique sur la pointeuse biométrique ou RFID"
    )
    supervisor = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='subordinates', verbose_name="Supérieur hiérarchique"
    )
    staff_position = models.ForeignKey(
        'StaffPosition', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='users', verbose_name="Poste / Grade hiérarchique"
    )

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"


class StaffPosition(models.Model):
    """Poste et niveau hiérarchique du personnel de l'établissement."""
    LEVEL_CHOICES = (
        (1, '1 - Direction Générale (Directeur / Proviseur)'),
        (2, '2 - Direction Adjointe / Censeur'),
        (3, '3 - Surveillance Générale / Vie Scolaire'),
        (4, '4 - Administration / Secrétariat / Comptabilité'),
        (5, '5 - Corps Enseignant'),
        (6, '6 - Personnel de Soutien / Technique'),
    )
    name = models.CharField(max_length=100, unique=True, verbose_name="Intitulé du poste")
    level = models.PositiveSmallIntegerField(choices=LEVEL_CHOICES, default=5, verbose_name="Niveau hiérarchique")
    department = models.CharField(max_length=100, blank=True, default='', verbose_name="Département / Service")
    can_validate_leaves = models.BooleanField(default=False, verbose_name="Peut valider les absences/congés")
    can_view_all_attendance = models.BooleanField(default=False, verbose_name="Accès à toutes les présences")
    can_manage_archives = models.BooleanField(default=False, verbose_name="Peut gérer les archives")

    class Meta:
        ordering = ['level', 'name']
        verbose_name = "Poste hiérarchique"
        verbose_name_plural = "Postes hiérarchiques"

    def __str__(self):
        return f"{self.name} (Niv. {self.level})"

class SchoolClass(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name="Nom de la classe")
    level = models.CharField(max_length=50, verbose_name="Niveau")
    classroom = models.CharField(max_length=50, blank=True, null=True, verbose_name="Salle de classe")
    nb_trimestres = models.PositiveSmallIntegerField(default=3, verbose_name="Nombre de trimestres")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Classe"
        verbose_name_plural = "Classes"

class ParentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, limit_choices_to={'role': 'PARENT'}, related_name='parent_profile')
    phone = models.CharField(max_length=20, verbose_name="Téléphone")
    address = models.CharField(max_length=255, verbose_name="Adresse")

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    class Meta:
        verbose_name = "Profil Parent"
        verbose_name_plural = "Profils Parents"

class StudentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, limit_choices_to={'role': 'STUDENT'}, related_name='student_profile')
    class_room = models.ForeignKey(SchoolClass, on_delete=models.SET_NULL, null=True, blank=True, related_name='students', verbose_name="Classe")
    registration_number = models.CharField(max_length=50, unique=True, verbose_name="Matricule")
    parent = models.ForeignKey(ParentProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='children', verbose_name="Parent")
    birth_date = models.DateField(null=True, blank=True, verbose_name="Date de naissance")
    birth_place = models.CharField(max_length=100, blank=True, default='', verbose_name="Lieu de naissance")
    address = models.CharField(max_length=255, blank=True, default='', verbose_name="Adresse")
    previous_school = models.CharField(max_length=150, blank=True, default='', verbose_name="École d'origine")
    secondary_guardian = models.ForeignKey(
        ParentProfile, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='secondary_children', verbose_name="2e Tuteur / Parent"
    )

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    class Meta:
        verbose_name = "Profil Élève"
        verbose_name_plural = "Profils Élèves"

class TeacherProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, limit_choices_to={'role': 'TEACHER'}, related_name='teacher_profile')
    subjects = models.ManyToManyField('academics.Subject', blank=True, related_name='teachers', verbose_name="Matières enseignées")

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    class Meta:
        verbose_name = "Profil Enseignant"
        verbose_name_plural = "Profils Enseignants"

class AdminProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, limit_choices_to={'role': 'ADMIN'}, related_name='admin_profile')
    position = models.CharField(max_length=100, default="Directeur", verbose_name="Poste")
    phone = models.CharField(max_length=20, blank=True, default="", verbose_name="Téléphone")

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    class Meta:
        verbose_name = "Profil Admin"
        verbose_name_plural = "Profils Admin"
