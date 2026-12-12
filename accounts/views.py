from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib import messages
from django.contrib.auth.forms import AuthenticationForm
from axes.exceptions import AxesBackendPermissionDenied

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.is_ajax() if hasattr(request, 'is_ajax') else request.headers.get('x-requested-with') == 'XMLHttpRequest':
        # Handled if we want to login via AJAX, but standard is fine
        pass

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        try:
            if form.is_valid():
                user = form.get_user()
                if user is not None:
                    login(request, user)
                    # Reset any impersonated role upon fresh login
                    if 'active_role' in request.session:
                        del request.session['active_role']
                    return redirect('dashboard')
                else:
                    messages.error(request, "Nom d'utilisateur ou mot de passe incorrect.")
            else:
                messages.error(request, "Nom d'utilisateur ou mot de passe incorrect.")
        except AxesBackendPermissionDenied:
            messages.error(request, "Trop de tentatives de connexion pour ce compte. Veuillez réessayer dans une heure.")
    else:
        form = AuthenticationForm()
        
    return render(request, 'login.html', {'form': form})

def logout_view(request):
    logout(request)
    messages.info(request, "Vous avez été déconnecté avec succès.")
    return redirect('login')


def _send_credentials_email(email, username, password, full_name=''):
    if not email:
        return
    from django.core.mail import send_mail
    from django.conf import settings
    subject = "Vos identifiants de connexion — ERP Scolaire"
    body = (
        f"Bonjour {full_name or username},\n\n"
        f"Votre compte a été créé sur la plateforme ERP Scolaire.\n"
        f"Identifiant : {username}\n"
        f"Mot de passe provisoire : {password}\n\n"
        f"Vous pourrez modifier votre mot de passe après connexion.\n"
    )
    send_mail(subject, body, getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@ecole.local'), [email], fail_silently=True)


def _gen_password(length=8):
    import secrets
    import string
    alphabet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(length))


def _unique_username(User, first_name, last_name, email=''):
    base = (email.split('@')[0] if email and '@' in email else f"{first_name}.{last_name}").lower().replace(' ', '') or 'user'
    username = base
    idx = 1
    while User.objects.filter(username=username).exists():
        username = f"{base}{idx}"
        idx += 1
    return username


def manage_accounts_view(request):
    """Gestion simplifiée des comptes, hiérarchie, inscriptions et imports CSV (admin)."""
    import csv
    import io
    from django.core.paginator import Paginator
    from django.db.models import Q
    from django.http import HttpResponse
    from django.shortcuts import get_object_or_404
    from accounts.models import User, StaffPosition, SchoolClass, StudentProfile, ParentProfile, TeacherProfile
    from archives.models import AlumniRecord

    if not request.user.is_authenticated:
        return redirect('login')
    if not (request.user.is_superuser or request.user.role == 'ADMIN'):
        messages.error(request, "Accès refusé : réservé à l'administration.")
        return redirect('/')

    tpl_type = request.GET.get('template')
    if tpl_type in ('students', 'teachers', 'alumni'):
        resp = HttpResponse(content_type='text/csv; charset=utf-8-sig')
        resp['Content-Disposition'] = f'attachment; filename="modele_{tpl_type}.csv"'
        writer = csv.writer(resp, delimiter=';')
        if tpl_type == 'students':
            writer.writerow(['prenom', 'nom', 'email', 'date_naissance', 'lieu_naissance', 'adresse', 'ecole_origine', 'classe', 'tuteur1_prenom', 'tuteur1_nom', 'tuteur1_tel', 'tuteur1_email'])
            writer.writerow(['Ali', 'Diallo', 'ali.diallo@ecole.com', '2012-05-14', 'Dakar', 'Dakar Plateau', 'École Les Palmiers', '6ème A', 'Marie', 'Diallo', '770001122', 'marie.diallo@mail.com'])
        elif tpl_type == 'teachers':
            writer.writerow(['prenom', 'nom', 'email', 'poste'])
            writer.writerow(['Jean', 'Dupont', 'jean.dupont@ecole.com', ''])
        else:
            writer.writerow(['nom_complet', 'matricule', 'annee_sortie', 'derniere_classe', 'decision'])
            writer.writerow(['Amina Koné', 'ARC-2024-001', '2024', 'Terminale S', 'GRADUATED'])
        return resp

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'create_student':
            fn = request.POST.get('first_name', '').strip()
            ln = request.POST.get('last_name', '').strip()
            email = request.POST.get('email', '').strip()
            birth_date = request.POST.get('birth_date') or None
            birth_place = request.POST.get('birth_place', '').strip()
            address = request.POST.get('address', '').strip()
            prev_school = request.POST.get('previous_school', '').strip()
            class_id = request.POST.get('class_id') or None
            if not (fn and ln):
                messages.error(request, "Prénom et nom de l'élève requis.")
                return redirect('manage_accounts')

            stu_uname = _unique_username(User, fn, ln, email)
            stu_pwd = _gen_password()
            stu_user = User.objects.create_user(
                username=stu_uname, password=stu_pwd, first_name=fn, last_name=ln, email=email, role='STUDENT'
            )

            def _make_guardian(prefix):
                g_fn = request.POST.get(f'{prefix}_first_name', '').strip()
                g_ln = request.POST.get(f'{prefix}_last_name', '').strip()
                g_phone = request.POST.get(f'{prefix}_phone', '').strip()
                g_email = request.POST.get(f'{prefix}_email', '').strip()
                if not (g_fn or g_ln):
                    return None, None
                g_uname = _unique_username(User, g_fn or 'tuteur', g_ln or ln, g_email)
                g_pwd = _gen_password()
                g_user = User.objects.create_user(
                    username=g_uname, password=g_pwd, first_name=g_fn, last_name=g_ln, email=g_email, role='PARENT'
                )
                g_prof = ParentProfile.objects.create(user=g_user, phone=g_phone or '-', address=address or '-')
                _send_credentials_email(g_email, g_uname, g_pwd, f"{g_fn} {g_ln}".strip())
                return g_prof, (g_uname, g_pwd)

            g1_prof, g1_creds = _make_guardian('g1')
            g2_prof, g2_creds = _make_guardian('g2')

            reg_num = f"MAT-{stu_user.id:05d}"
            StudentProfile.objects.create(
                user=stu_user,
                class_room_id=class_id,
                registration_number=reg_num,
                parent=g1_prof,
                secondary_guardian=g2_prof,
                birth_date=birth_date,
                birth_place=birth_place,
                address=address,
                previous_school=prev_school,
            )
            _send_credentials_email(email, stu_uname, stu_pwd, f"{fn} {ln}".strip())
            msg = f"Élève créé : {stu_uname} / mot de passe : {stu_pwd}"
            if g1_creds:
                msg += f" | Tuteur 1 : {g1_creds[0]} / {g1_creds[1]}"
            if g2_creds:
                msg += f" | Tuteur 2 : {g2_creds[0]} / {g2_creds[1]}"
            messages.success(request, msg)
            return redirect('manage_accounts')

        if action == 'import_csv':
            import_type = request.POST.get('import_type', 'students')
            csv_file = request.FILES.get('csv_file')
            if not csv_file:
                messages.error(request, "Veuillez sélectionner un fichier CSV ou Excel (.xlsx).")
                return redirect('manage_accounts')
            if csv_file.name.lower().endswith('.xlsx'):
                import openpyxl
                wb = openpyxl.load_workbook(csv_file, data_only=True)
                ws = wb.active
                rows_iter = list(ws.iter_rows(values_only=True))
                if not rows_iter:
                    messages.error(request, "Le fichier Excel est vide.")
                    return redirect('manage_accounts')
                headers = [str(h or '').strip() for h in rows_iter[0]]
                reader = [dict(zip(headers, r)) for r in rows_iter[1:] if any(r)]
            else:
                raw = csv_file.read().decode('utf-8-sig', errors='replace')
                dialect = csv.Sniffer().sniff(raw[:1024], delimiters=';,') if raw.strip() else csv.excel
                reader = csv.DictReader(io.StringIO(raw), dialect=dialect)
            created_count = 0
            for row in reader:
                norm = {k.strip().lower(): (v or '').strip() for k, v in row.items() if k}
                if import_type == 'students':
                    fn = norm.get('prenom') or norm.get('first_name', '')
                    ln = norm.get('nom') or norm.get('last_name', '')
                    if not (fn and ln):
                        continue
                    email = norm.get('email', '')
                    uname = _unique_username(User, fn, ln, email)
                    u = User.objects.create_user(username=uname, password=_gen_password(), first_name=fn, last_name=ln, email=email, role='STUDENT')
                    cls_name = norm.get('classe') or norm.get('class', '')
                    cls_obj = SchoolClass.objects.filter(name__iexact=cls_name).first() if cls_name else None
                    g_prof = None
                    g_fn, g_ln = norm.get('tuteur1_prenom', ''), norm.get('tuteur1_nom', '')
                    if g_fn or g_ln:
                        gu = User.objects.create_user(
                            username=_unique_username(User, g_fn or 'tuteur', g_ln or ln, norm.get('tuteur1_email', '')),
                            password=_gen_password(), first_name=g_fn, last_name=g_ln, email=norm.get('tuteur1_email', ''), role='PARENT'
                        )
                        g_prof = ParentProfile.objects.create(user=gu, phone=norm.get('tuteur1_tel', '-'), address=norm.get('adresse', '-'))
                    StudentProfile.objects.create(
                        user=u, class_room=cls_obj, registration_number=f"MAT-{u.id:05d}", parent=g_prof,
                        birth_date=norm.get('date_naissance') or None, birth_place=norm.get('lieu_naissance', ''),
                        address=norm.get('adresse', ''), previous_school=norm.get('ecole_origine', '')
                    )
                    created_count += 1
                elif import_type == 'teachers':
                    fn = norm.get('prenom') or norm.get('first_name', '')
                    ln = norm.get('nom') or norm.get('last_name', '')
                    if not (fn and ln):
                        continue
                    email = norm.get('email', '')
                    u = User.objects.create_user(
                        username=_unique_username(User, fn, ln, email), password=_gen_password(),
                        first_name=fn, last_name=ln, email=email, role='TEACHER'
                    )
                    TeacherProfile.objects.create(user=u)
                    created_count += 1
                elif import_type == 'alumni':
                    name = norm.get('nom_complet') or norm.get('student_name', '')
                    reg = norm.get('matricule') or norm.get('registration_number', '')
                    if not (name and reg) or AlumniRecord.objects.filter(registration_number=reg).exists():
                        continue
                    AlumniRecord.objects.create(
                        student_name=name, registration_number=reg,
                        exit_year=norm.get('annee_sortie', '2025'), last_class=norm.get('derniere_classe', '-'),
                        final_decision=norm.get('decision', 'GRADUATED'), archived_by=request.user
                    )
                    created_count += 1
            messages.success(request, f"Import terminé : {created_count} enregistrement(s) créé(s).")
            return redirect('manage_accounts')

        if action == 'create_user':
            first_name = request.POST.get('first_name', '').strip()
            last_name = request.POST.get('last_name', '').strip()
            username = request.POST.get('username', '').strip()
            role = request.POST.get('role', 'TEACHER')
            pos_id = request.POST.get('staff_position_id') or None
            raw_pwd = request.POST.get('password', '').strip()

            if not username:
                base = f"{first_name}.{last_name}".lower().replace(' ', '') or 'user'
                username = base
                idx = 1
                while User.objects.filter(username=username).exists():
                    username = f"{base}{idx}"
                    idx += 1

            if User.objects.filter(username=username).exists():
                messages.error(request, f"L'identifiant '{username}' existe déjà.")
            else:
                if not raw_pwd:
                    alphabet = string.ascii_letters + string.digits
                    raw_pwd = ''.join(secrets.choice(alphabet) for _ in range(8))
                new_user = User.objects.create_user(
                    username=username,
                    password=raw_pwd,
                    first_name=first_name,
                    last_name=last_name,
                    role=role,
                    staff_position_id=pos_id,
                )
                messages.success(
                    request,
                    f"Compte créé : identifiant '{new_user.username}' | mot de passe provisoire : {raw_pwd}"
                )
            return redirect('manage_accounts')

        target_id = request.POST.get('user_id')
        target = get_object_or_404(User, id=target_id)

        if action == 'reset_password':
            new_pwd = request.POST.get('new_password', '').strip()
            if len(new_pwd) < 6:
                messages.error(request, "Le mot de passe doit contenir au moins 6 caractères.")
            else:
                target.set_password(new_pwd)
                target.save(update_fields=['password'])
                messages.success(request, f"Mot de passe mis à jour pour {target.username}.")
        elif action == 'toggle_active':
            if target == request.user:
                messages.error(request, "Vous ne pouvez pas désactiver votre propre compte.")
            else:
                target.is_active = not target.is_active
                target.save(update_fields=['is_active'])
                state = "activé" if target.is_active else "désactivé"
                messages.success(request, f"Compte {target.username} {state}.")
        elif action == 'update_hierarchy':
            pos_id = request.POST.get('staff_position_id') or None
            sup_id = request.POST.get('supervisor_id') or None
            if sup_id and str(sup_id) == str(target.id):
                messages.error(request, "Un utilisateur ne peut pas être son propre supérieur.")
            else:
                target.staff_position_id = pos_id
                target.supervisor_id = sup_id
                target.save(update_fields=['staff_position_id', 'supervisor_id'])
                messages.success(request, f"Hiérarchie mise à jour pour {target.username}.")
        return redirect('manage_accounts')

    q = request.GET.get('q', '').strip()
    tab = request.GET.get('tab', 'all').strip()

    users_qs = User.objects.select_related('staff_position', 'supervisor', 'student_profile__class_room').order_by(
        'role', 'last_name', 'first_name', 'username'
    )
    if tab == 'hierarchy':
        users_qs = users_qs.filter(Q(staff_position__isnull=False) | Q(role__in=['ADMIN', 'STAFF'])).order_by(
            'staff_position__level', 'role', 'last_name', 'first_name'
        )
    elif tab in ('ADMIN', 'TEACHER', 'STUDENT', 'PARENT', 'STAFF'):
        users_qs = users_qs.filter(role=tab)

    if q:
        users_qs = users_qs.filter(
            Q(username__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(email__icontains=q)
            | Q(student_profile__class_room__name__icontains=q)
        )

    paginator = Paginator(users_qs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'accounts/manage_accounts.html', {
        'users_page': page_obj,
        'positions': StaffPosition.objects.all(),
        'classes': SchoolClass.objects.all().order_by('name'),
        'supervisors': User.objects.filter(role__in=['ADMIN', 'STAFF', 'TEACHER'], is_active=True).order_by('first_name', 'last_name', 'username'),
        'q': q,
        'tab': tab,
        'active_role': 'admin',
    })
