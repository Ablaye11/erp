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


def manage_accounts_view(request):
    """Gestion simplifiée des comptes et mots de passe (réservée à l'administrateur)."""
    from django.contrib.auth.decorators import login_required
    from django.core.paginator import Paginator
    from django.db.models import Q
    from django.shortcuts import get_object_or_404
    from accounts.models import User

    if not request.user.is_authenticated:
        return redirect('login')
    if not (request.user.is_superuser or request.user.role == 'ADMIN'):
        messages.error(request, "Accès refusé : réservé à l'administration.")
        return redirect('/')

    if request.method == 'POST':
        action = request.POST.get('action')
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
        return redirect('manage_accounts')

    q = request.GET.get('q', '').strip()
    role_filter = request.GET.get('role', '').strip()

    users_qs = User.objects.all().order_by('role', 'last_name', 'first_name', 'username')
    if q:
        users_qs = users_qs.filter(
            Q(username__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(email__icontains=q)
        )
    if role_filter:
        users_qs = users_qs.filter(role=role_filter)

    paginator = Paginator(users_qs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'accounts/manage_accounts.html', {
        'users_page': page_obj,
        'q': q,
        'role_filter': role_filter,
        'active_role': 'admin',
    })
