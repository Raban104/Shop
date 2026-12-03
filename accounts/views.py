from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from .models import Profile


# ---------- helpers (inline, no decorators.py) ----------
def _is_admin(user):
    return user.is_authenticated and user.is_superuser


def _is_worker(user):
    return user.is_authenticated and not user.is_superuser


# ---------- auth ----------
def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        
        # Check if user exists but is inactive
        try:
            user_check = User.objects.get(username=username)
            if not user_check.is_active:
                messages.error(request, "Your account has been deactivated. Please contact the admin.")
                return render(request, 'accounts/login.html')
        except User.DoesNotExist:
            pass

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('home')
        messages.error(request, "Invalid username or password.")

    return render(request, 'accounts/login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def home_redirect(request):
    if request.user.is_superuser:
        return redirect('warehouse_list')
    return redirect('worker_scan')


# ---------- admin: create worker ----------
def create_worker(request):
    if not _is_admin(request.user):
        return redirect('login')

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        username = request.POST.get('username', '').strip()
        mobile = request.POST.get('mobile', '').strip()
        password = request.POST.get('password', '')

        errors = []
        if not full_name:
            errors.append("Full name is required.")
        if not username:
            errors.append("Username is required.")
        elif User.objects.filter(username=username).exists():
            errors.append("This username is already taken.")
        if not mobile.isdigit() or len(mobile) < 10:
            errors.append("Enter a valid mobile number (at least 10 digits).")
        if len(password) < 4:
            errors.append("Password must be at least 4 characters.")

        if errors:
            for e in errors:
                messages.error(request, e)
        else:
            user = User.objects.create_user(username=username, password=password)
            Profile.objects.create(
                user=user,
                full_name=full_name,
                mobile=mobile,
                plain_password=password,
            )
            messages.success(request, f"Worker '{full_name}' created successfully.")
            return redirect('worker_list')

    return render(request, 'accounts/create_worker.html')


# ---------- admin: worker list (password visible) ----------
def worker_list(request):
    if not _is_admin(request.user):
        return redirect('login')

    workers = Profile.objects.filter(user__is_superuser=False).select_related('user').order_by('full_name')
    return render(request, 'accounts/worker_list.html', {'workers': workers})


# ---------- admin: reset worker password ----------
def reset_password(request, worker_id):
    if not _is_admin(request.user):
        return redirect('login')

    try:
        profile = Profile.objects.get(user__id=worker_id, user__is_superuser=False)
    except Profile.DoesNotExist:
        messages.error(request, "Worker not found.")
        return redirect('worker_list')

    if request.method == 'POST':
        new_password = request.POST.get('new_password', '').strip()
        if len(new_password) < 4:
            messages.error(request, "Password must be at least 4 characters.")
        else:
            profile.user.set_password(new_password)
            profile.user.save()
            profile.plain_password = new_password
            profile.save()
            messages.success(request, f"Password updated for {profile.full_name}.")
            return redirect('worker_list')

    return render(request, 'accounts/reset_password.html', {'profile': profile})

# ---------- admin: edit worker ----------
def edit_worker(request, worker_id):
    if not _is_admin(request.user):
        return redirect('login')

    try:
        profile = Profile.objects.get(user__id=worker_id, user__is_superuser=False)
    except Profile.DoesNotExist:
        messages.error(request, "Worker not found.")
        return redirect('worker_list')

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        username = request.POST.get('username', '').strip()
        mobile = request.POST.get('mobile', '').strip()

        errors = []
        if not full_name: errors.append("Full name is required.")
        if not username: errors.append("Username is required.")
        elif User.objects.filter(username=username).exclude(id=worker_id).exists():
            errors.append("This username is already taken.")
        if not mobile.isdigit() or len(mobile) < 10:
            errors.append("Enter a valid mobile number.")

        if errors:
            for e in errors: messages.error(request, e)
        else:
            profile.full_name = full_name
            profile.mobile = mobile
            profile.user.username = username
            profile.user.save()
            profile.save()
            messages.success(request, f"Worker '{full_name}' updated.")
            return redirect('worker_list')

    return render(request, 'accounts/edit_worker.html', {'profile': profile})


# ---------- admin: toggle worker active status ----------
def toggle_worker(request, worker_id):
    if not _is_admin(request.user):
        return redirect('login')

    try:
        profile = Profile.objects.get(user__id=worker_id, user__is_superuser=False)
    except Profile.DoesNotExist:
        messages.error(request, "Worker not found.")
        return redirect('worker_list')

    # Toggle the active status
    profile.user.is_active = not profile.user.is_active
    profile.user.save()

    status = "Activated" if profile.user.is_active else "Deactivated"
    messages.success(request, f"Worker '{profile.full_name}' is now {status}.")
    return redirect('worker_list')