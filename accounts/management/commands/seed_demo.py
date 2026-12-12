from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import User, StaffPosition, SchoolClass, StudentProfile, TeacherProfile, ParentProfile
from attendance.models import PointeuseDevice, AttendanceLog
from archives.models import AlumniRecord, ArchivedReportCard


class Command(BaseCommand):
    help = "Génère des données de démonstration complètes pour présentation client."

    def handle(self, *args, **options):
        # 0. Hiérarchie de l'établissement
        hierarchy = [
            (1, 'Directeur général', 'Direction Générale', True, True, True),
            (2, 'Directeur général adjoint', 'Direction Générale', True, True, True),
            (3, 'Président de la commission scientifique', 'Commission Scientifique', True, True, True),
            (4, 'Directeur des études', 'Direction des Études', True, True, True),
            (5, 'Responsable Communication', 'Communication', False, False, False),
            (6, 'Responsable Comptabilité', 'Comptabilité', False, False, True),
        ]
        for lvl, name, dept, leaves, att, arch in hierarchy:
            StaffPosition.objects.update_or_create(
                name=name,
                defaults={
                    'level': lvl,
                    'department': dept,
                    'can_validate_leaves': leaves,
                    'can_view_all_attendance': att,
                    'can_manage_archives': arch,
                },
            )

        # 1. Comptes de démonstration
        admin_u, _ = User.objects.get_or_create(
            username='demo_admin',
            defaults={'first_name': 'Directeur', 'last_name': 'Admin', 'email': 'admin@ecole.demo', 'role': 'ADMIN', 'is_staff': True, 'is_superuser': True}
        )
        admin_u.set_password('demo1234')
        admin_u.save()

        teacher_u, _ = User.objects.get_or_create(
            username='demo_prof',
            defaults={'first_name': 'Jean', 'last_name': 'Dupont', 'email': 'prof@ecole.demo', 'role': 'TEACHER', 'badge_id': 'PROF-001'}
        )
        teacher_u.set_password('demo1234')
        teacher_u.save()
        TeacherProfile.objects.get_or_create(user=teacher_u)

        parent_u, _ = User.objects.get_or_create(
            username='demo_parent',
            defaults={'first_name': 'Marie', 'last_name': 'Diallo', 'email': 'parent@ecole.demo', 'role': 'PARENT'}
        )
        parent_u.set_password('demo1234')
        parent_u.save()
        parent_p, _ = ParentProfile.objects.get_or_create(user=parent_u)

        student_u, _ = User.objects.get_or_create(
            username='demo_eleve',
            defaults={'first_name': 'Ali', 'last_name': 'Diallo', 'email': 'eleve@ecole.demo', 'role': 'STUDENT', 'badge_id': 'ELV-101'}
        )
        student_u.set_password('demo1234')
        student_u.save()

        # 2. Classes & Élève
        cls_6a, _ = SchoolClass.objects.get_or_create(name='6ème A', defaults={'level': 'Collège'})
        SchoolClass.objects.get_or_create(name='Terminale S', defaults={'level': 'Lycée'})
        StudentProfile.objects.get_or_create(
            user=student_u,
            defaults={'registration_number': 'MAT-2026-101', 'class_room': cls_6a, 'parent': parent_p}
        )

        # 3. Pointeuses & Pointages du jour
        dev1, _ = PointeuseDevice.objects.get_or_create(
            name='Entrée Principale',
            defaults={'brand': 'ZKTeco', 'connection_type': 'TCP_IP', 'ip_address': '192.168.1.201', 'port': 4370}
        )
        PointeuseDevice.objects.get_or_create(
            name='Portail Professeurs',
            defaults={'brand': 'Hikvision', 'connection_type': 'HTTP_WEBHOOK'}
        )

        now = timezone.now()
        if not AttendanceLog.objects.filter(badge_id='ELV-101', timestamp__date=now.date()).exists():
            AttendanceLog.objects.create(user=student_u, badge_id='ELV-101', device=dev1, punch_type='IN', status='ON_TIME', source='DEVICE', timestamp=now)
        if not AttendanceLog.objects.filter(badge_id='PROF-001', timestamp__date=now.date()).exists():
            AttendanceLog.objects.create(user=teacher_u, badge_id='PROF-001', device=dev1, punch_type='IN', status='LATE', source='DEVICE', timestamp=now, notes='Retard 10 min')
        if not AttendanceLog.objects.filter(badge_id='INCONNU-99', timestamp__date=now.date()).exists():
            AttendanceLog.objects.create(user=None, badge_id='INCONNU-99', device=dev1, punch_type='IN', status='ON_TIME', source='DEVICE', timestamp=now)

        # 4. Archives & Anciens Élèves
        alumni_data = [
            ('Amina Koné', 'ARC-2024-001', '2024', 'Terminale S', 'GRADUATED'),
            ('Moussa Traoré', 'ARC-2023-014', '2023', '3ème A', 'TRANSFERRED'),
            ('Fatou Ndiaye', 'ARC-2025-008', '2025', 'Terminale L', 'GRADUATED'),
        ]
        for name, reg, year, cls_name, dec in alumni_data:
            rec, created = AlumniRecord.objects.get_or_create(
                registration_number=reg,
                defaults={'student_name': name, 'exit_year': year, 'last_class': cls_name, 'final_decision': dec, 'archived_by': admin_u}
            )
            if created:
                ArchivedReportCard.objects.create(
                    alumni=rec, academic_year=f"{int(year)-1}-{year}", class_name=cls_name, term='Trimestre 3', average=15.75, rank='2e'
                )

        self.stdout.write(self.style.SUCCESS("Données de démonstration créées avec succès !"))

