import io
import json
from datetime import datetime
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import ParentProfile, SchoolClass, StaffPosition, StudentProfile, User
from archives.models import AlumniRecord, ArchivedReportCard, SchoolArchiveDocument
from attendance.models import AttendanceLog, AttendanceScheduleRule, PointeuseDevice
from core.models import Notification
from finances.models import PayrollRecord, SchoolExpense, StaffSalaryConfig


class FullERPRolesAndHierarchyTest(TestCase):
    def setUp(self):
        # 1. Hiérarchie du personnel
        self.pos_director = StaffPosition.objects.create(
            name="Directeur", level=1, department="Direction",
            can_validate_leaves=True, can_view_all_attendance=True, can_manage_archives=True,
        )
        self.pos_censeur = StaffPosition.objects.create(
            name="Censeur", level=2, department="Pédagogie",
            can_validate_leaves=True, can_view_all_attendance=False, can_manage_archives=False,
        )
        self.pos_teacher = StaffPosition.objects.create(
            name="Professeur", level=5, department="Enseignement",
        )

        # 2. Utilisateurs de chaque rôle
        self.admin = User.objects.create_user(
            username="directeur", password="pwd", role="ADMIN",
            badge_id="B001", staff_position=self.pos_director,
        )
        self.censeur = User.objects.create_user(
            username="censeur", password="pwd", role="STAFF",
            badge_id="B002", staff_position=self.pos_censeur, supervisor=self.admin,
        )
        self.teacher = User.objects.create_user(
            username="prof1", password="pwd", role="TEACHER",
            badge_id="B003", staff_position=self.pos_teacher, supervisor=self.censeur,
        )
        self.parent_user = User.objects.create_user(
            username="parent1", password="pwd", role="PARENT",
        )
        self.parent_profile = ParentProfile.objects.create(
            user=self.parent_user, phone="770000000", address="Dakar",
        )
        self.school_class = SchoolClass.objects.create(name="Terminale S1", level="Terminale")
        self.student_user = User.objects.create_user(
            username="eleve1", password="pwd", role="STUDENT", badge_id="B004",
        )
        self.student_profile = StudentProfile.objects.create(
            user=self.student_user, class_room=self.school_class,
            registration_number="MAT-2026-01", parent=self.parent_profile,
        )

        # 3. Règle d'horaire (08:00 + 10 min tolérance)
        AttendanceScheduleRule.objects.create(
            role="STUDENT", expected_arrival="08:00:00", expected_departure="17:00:00", grace_minutes=10,
        )
        AttendanceScheduleRule.objects.create(
            role="TEACHER", expected_arrival="08:00:00", expected_departure="17:00:00", grace_minutes=10,
        )

        # 4. Pointeuse Webhook
        self.device = PointeuseDevice.objects.create(
            name="Pointeuse Entrée", brand="ZKTeco", connection_type="HTTP_WEBHOOK",
        )

    def test_webhook_late_punch_and_notifications(self):
        client = Client()
        # Élève pointe en retard à 08:25 -> LATE + Notification au parent
        res = client.post(
            reverse("attendance:webhook_api"),
            data=json.dumps({"badge_id": "B004", "timestamp": "2026-12-10 08:25:00", "punch_type": "IN"}),
            content_type="application/json",
            HTTP_X_DEVICE_TOKEN=self.device.api_token,
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["punch_status"], "LATE")
        self.assertTrue(Notification.objects.filter(user=self.parent_user, notification_type="ABSENCE").exists())

        # Professeur pointe en retard à 08:30 -> LATE + Notification au supérieur (censeur)
        res2 = client.post(
            reverse("attendance:webhook_api"),
            data=json.dumps({"badge_id": "B003", "timestamp": "2026-12-10 08:30:00", "punch_type": "IN"}),
            content_type="application/json",
            HTTP_X_DEVICE_TOKEN=self.device.api_token,
        )
        self.assertEqual(res2.status_code, 201)
        self.assertTrue(Notification.objects.filter(user=self.censeur, notification_type="ABSENCE").exists())

    def test_role_and_hierarchy_visibility_attendance(self):
        now = timezone.now()
        AttendanceLog.objects.create(user=self.admin, badge_id="B001", timestamp=now, status="PRESENT")
        AttendanceLog.objects.create(user=self.censeur, badge_id="B002", timestamp=now, status="PRESENT")
        AttendanceLog.objects.create(user=self.teacher, badge_id="B003", timestamp=now, status="LATE")
        AttendanceLog.objects.create(user=self.student_user, badge_id="B004", timestamp=now, status="LATE")

        client = Client()
        # Admin voit tout (4 logs)
        client.force_login(self.admin)
        resp = client.get(reverse("attendance:dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["total_today"], 4)

        # Censeur voit ses pointages + ceux de son subordonné (teacher) = 2 logs
        client.force_login(self.censeur)
        resp = client.get(reverse("attendance:dashboard"))
        self.assertEqual(resp.context["total_today"], 2)

        # Parent voit uniquement son enfant (student_user) = 1 log
        client.force_login(self.parent_user)
        resp = client.get(reverse("attendance:dashboard"))
        self.assertEqual(resp.context["total_today"], 1)

        # Élève voit uniquement ses propres pointages = 1 log
        client.force_login(self.student_user)
        resp = client.get(reverse("attendance:dashboard"))
        self.assertEqual(resp.context["total_today"], 1)

    def test_archives_permissions_and_year_end_closure(self):
        client = Client()
        # Enseignant n'a pas accès aux archives -> redirection
        client.force_login(self.teacher)
        resp = client.get(reverse("archives:dashboard"))
        self.assertEqual(resp.status_code, 302)

        # Admin a accès et peut clôturer la classe Terminale S1
        client.force_login(self.admin)
        resp = client.post(reverse("archives:year_end_archive"), {
            "class_name": "Terminale S1",
            "exit_year": "2026",
        })
        self.assertEqual(resp.status_code, 302)
        alumni = AlumniRecord.objects.get(registration_number="MAT-2026-01")
        self.assertEqual(alumni.last_class, "Terminale S1")

        # Vérification publique par QR Code
        verify_resp = client.get(reverse("archives:verify_document", args=[alumni.verification_code]))
        self.assertEqual(verify_resp.status_code, 200)
        self.assertTrue(verify_resp.context["is_valid"])

    def test_finances_expenses_and_payroll(self):
        exp = SchoolExpense.objects.create(
            title="Achat papier", category="SUPPLIES", amount=25000, recorded_by=self.admin,
        )
        cfg = StaffSalaryConfig.objects.create(
            user=self.teacher, base_salary=200000, late_penalty_per_day=2000,
        )
        payroll = PayrollRecord.objects.create(
            user=self.teacher, month="2026-12", base_salary=cfg.base_salary,
            days_present=20, late_count=1, deductions=2000, net_salary=198000,
        )
        self.assertEqual(exp.amount, 25000)
        self.assertEqual(payroll.net_salary, 198000)

