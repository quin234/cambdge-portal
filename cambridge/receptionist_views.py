from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Q
from django.utils import timezone

from .models import Student, Course, Unit, RegisteredUnits, Teacher, TeacherAttendance
from .forms import ReceptionistLoginForm, StudentRegistrationForm, StudentUpdateForm, ReportsFilterForm


def _is_receptionist(user):
    """Simple gate: use is_staff for receptionist access by default.
    Can be replaced with group/permission checks if available.
    """
    return user.is_authenticated and user.is_staff


def receptionist_login(request):
    """Authenticate receptionist using built-in User model."""
    if request.method == 'POST':
        form = ReceptionistLoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)
            if user is not None and _is_receptionist(user):
                login(request, user)
                messages.success(request, f"Welcome, {user.get_username()}!")
                return redirect('cambridge:receptionist_dashboard')
            messages.error(request, 'Invalid credentials or insufficient permissions.')
    else:
        form = ReceptionistLoginForm()
    return render(request, 'cambridge/receptionist_login.html', {'form': form})


def receptionist_logout(request):
    if request.user.is_authenticated:
        logout(request)
    messages.success(request, 'Logged out successfully.')
    return redirect('cambridge:receptionist_login')


def receptionist_required(view_func):
    def _wrapped(request, *args, **kwargs):
        if not _is_receptionist(request.user):
            return redirect('cambridge:receptionist_login')
        return view_func(request, *args, **kwargs)
    return _wrapped


@receptionist_required
def receptionist_dashboard(request):
    total_students = Student.objects.count()
    total_courses = Course.objects.count()

    # Optional quick search for a student to edit
    query = request.GET.get('q', '').strip()
    student_match = None
    if query:
        student_match = Student.objects.filter(
            Q(studentID__icontains=query) | Q(student_name__icontains=query)
        ).order_by('student_name').first()

    context = {
        'total_students': total_students,
        'total_courses': total_courses,
        'student_match': student_match,
    }
    return render(request, 'cambridge/receptionist_dashboard.html', context)


# ---------- Attendance (Reuse TeacherAttendance model) ----------
def _get_or_create_receptionist_teacher(user):
    """Map the logged-in receptionist (User) to a Teacher record for attendance tracking."""
    teacher_id = user.username
    teacher_name = user.get_full_name() or user.username
    defaults = {
        'teacher_name': teacher_name,
        'email': f"{user.username}@example.com",
        'phone': 'N/A',
        'department': 'Reception',
        'password': '123456',
        'is_active': True,
    }
    teacher, _ = Teacher.objects.get_or_create(teacher_id=teacher_id, defaults=defaults)
    return teacher


def receptionist_sign_in(request):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Only POST method allowed'})

    if not _is_receptionist(request.user):
        return JsonResponse({'success': False, 'message': 'Receptionist not authenticated'})

    teacher = _get_or_create_receptionist_teacher(request.user)

    try:
        now = timezone.now()
        local_time = now + timezone.timedelta(hours=0)
        current_date = local_time.date()

        try:
            attendance = TeacherAttendance.objects.get(teacher=teacher, attendance_date=current_date)
            if not attendance.logout_time:
                local_time_in = attendance.login_time + timezone.timedelta(minutes=-10)
                return JsonResponse({
                    'success': False,
                    'message': 'You are already signed in for today',
                    'status': 'signed_in',
                    'time_in': local_time_in.strftime('%I:%M %p')
                })
            else:
                local_time_in = attendance.login_time + timezone.timedelta(minutes=-10)
                local_time_out = attendance.logout_time + timezone.timedelta(minutes=-10)
                return JsonResponse({
                    'success': False,
                    'message': f'You have already signed in today from {local_time_in.strftime("%I:%M %p")} to {local_time_out.strftime("%I:%M %p")}. Only one sign-in per day is allowed.',
                    'status': 'already_signed_in_today',
                    'time_in': local_time_in.strftime('%I:%M %p'),
                    'time_out': local_time_out.strftime('%I:%M %p')
                })
        except TeacherAttendance.DoesNotExist:
            attendance = TeacherAttendance.objects.create(teacher=teacher, login_time=local_time)

        return JsonResponse({
            'success': True,
            'message': f'Successfully signed in at {local_time.strftime("%I:%M %p")}',
            'status': 'signed_in',
            'time_in': local_time.strftime('%I:%M %p'),
            'sign_in_disabled': True,
            'sign_out_enabled': True
        })
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'Error signing in: {str(e)}'})


def receptionist_sign_out(request):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Only POST method allowed'})

    if not _is_receptionist(request.user):
        return JsonResponse({'success': False, 'message': 'Receptionist not authenticated'})

    teacher = _get_or_create_receptionist_teacher(request.user)

    try:
        current_time = timezone.now()
        local_time = current_time + timezone.timedelta(minutes=-10)
        current_date = local_time.date()

        try:
            attendance = TeacherAttendance.objects.get(teacher=teacher, attendance_date=current_date)
        except TeacherAttendance.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'You are not signed in for today'})

        if attendance.logout_time:
            return JsonResponse({'success': False, 'message': 'You are already signed out for today', 'status': 'signed_out'})

        time_diff = timezone.now() - attendance.login_time
        hours_diff = time_diff.total_seconds() / 3600
        if hours_diff < 1.0:
            sign_out_time = attendance.login_time + timezone.timedelta(hours=1)
            local_sign_out_time = sign_out_time + timezone.timedelta(minutes=-10)
            return JsonResponse({
                'success': False,
                'message': 'You can sign out after at least 1 hour',
                'status': 'signed_in',
                'can_sign_out_at': local_sign_out_time.strftime('%I:%M %p'),
                'hours_remaining': round(1.0 - hours_diff, 2),
                'time_restriction': True
            })

        attendance.logout_time = local_time
        attendance.save()
        return JsonResponse({
            'success': True,
            'message': f'Successfully signed out at {local_time.strftime("%I:%M %p")}',
            'status': 'signed_out',
            'time_out': local_time.strftime('%I:%M %p'),
            'sign_out_disabled': True,
            'sign_in_disabled': True
        })
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'Error signing out: {str(e)}'})


def get_receptionist_attendance_status(request):
    if not _is_receptionist(request.user):
        return JsonResponse({'success': False, 'message': 'Receptionist not authenticated'})

    try:
        teacher = _get_or_create_receptionist_teacher(request.user)
        current_time = timezone.now()
        local_time = current_time + timezone.timedelta(minutes=-10)
        current_date = local_time.date()

        try:
            attendance = TeacherAttendance.objects.get(teacher=teacher, attendance_date=current_date)
            if attendance.logout_time:
                local_time_in = attendance.login_time + timezone.timedelta(minutes=-10)
                local_time_out = attendance.logout_time + timezone.timedelta(minutes=-10)
                return JsonResponse({
                    'success': True,
                    'status': 'signed_out',
                    'message': 'You are currently signed out.',
                    'time_in': local_time_in.strftime('%I:%M %p'),
                    'time_out': local_time_out.strftime('%I:%M %p'),
                    'sign_in_disabled': True,
                    'sign_out_disabled': True
                })
            else:
                now = timezone.now()
                time_diff = now - attendance.login_time
                hours_diff = time_diff.total_seconds() / 3600
                local_time_in = attendance.login_time + timezone.timedelta(minutes=-10)
                if hours_diff < 1.0:
                    sign_out_time = attendance.login_time + timezone.timedelta(hours=1)
                    local_sign_out_time = sign_out_time + timezone.timedelta(minutes=-10)
                    return JsonResponse({
                        'success': True,
                        'status': 'signed_in',
                        'message': f'You are signed in since {local_time_in.strftime("%I:%M %p")}. You can sign out at {local_sign_out_time.strftime("%I:%M %p")}',
                        'time_in': local_time_in.strftime('%I:%M %p'),
                        'can_sign_out_at': local_sign_out_time.strftime('%I:%M %p'),
                        'hours_remaining': round(1.0 - hours_diff, 2),
                        'sign_in_disabled': True,
                        'sign_out_enabled': True,
                        'time_restriction': True
                    })
                else:
                    return JsonResponse({
                        'success': True,
                        'status': 'signed_in',
                        'message': f'You are signed in since {local_time_in.strftime("%I:%M %p")}. You can sign out now.',
                        'time_in': local_time_in.strftime('%I:%M %p'),
                        'can_sign_out': True,
                        'sign_in_disabled': True,
                        'sign_out_enabled': True
                    })
        except TeacherAttendance.DoesNotExist:
            return JsonResponse({
                'success': True,
                'status': 'signed_out',
                'message': 'You are currently signed out.',
                'sign_in_enabled': True,
                'sign_out_disabled': True
            })
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'Error getting attendance status: {str(e)}'})


def get_receptionist_weekly_attendance(request):
    if not _is_receptionist(request.user):
        return JsonResponse({'success': False, 'message': 'Receptionist not authenticated'})

    try:
        teacher = _get_or_create_receptionist_teacher(request.user)
        current_time = timezone.now()
        local_time = current_time + timezone.timedelta(minutes=-10)
        current_date = local_time.date()

        days_since_monday = current_date.weekday()
        monday_date = current_date - timezone.timedelta(days=days_since_monday)

        attendance_records = TeacherAttendance.objects.filter(
            teacher=teacher,
            attendance_date__gte=monday_date,
            attendance_date__lte=current_date
        ).order_by('attendance_date')

        weekdays = []
        current_weekday = monday_date
        while current_weekday <= current_date:
            weekdays.append(current_weekday)
            current_weekday += timezone.timedelta(days=1)

        day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        attendance_data = []
        for weekday in weekdays:
            record = attendance_records.filter(attendance_date=weekday).first()
            day_name = day_names[weekday.weekday()]
            if record:
                sign_in_time = record.login_time.strftime('%I:%M %p')
                if record.logout_time:
                    sign_out_time = record.logout_time.strftime('%I:%M %p')
                else:
                    sign_out_time = 'Not signed out' if record.attendance_date == current_date else 'Never left School'
            else:
                sign_in_time = 'No record'
                sign_out_time = 'No record'

            attendance_data.append({
                'day_name': day_name,
                'date': weekday.strftime('%Y-%m-%d'),
                'sign_in_time': sign_in_time,
                'sign_out_time': sign_out_time,
                'has_record': record is not None
            })

        return JsonResponse({
            'success': True,
            'attendance_data': attendance_data,
            'week_start': monday_date.strftime('%Y-%m-%d'),
            'week_end': current_date.strftime('%Y-%m-%d')
        })
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'Error getting weekly attendance: {str(e)}'})


@receptionist_required
def student_register(request):
    """Create a new student."""
    if request.method == 'POST':
        form = StudentRegistrationForm(request.POST)
        if form.is_valid():
            student = form.save()
            # Set the nominal roll registration date
            student.next_semester_registration_date = timezone.now()
            student.save()
            messages.success(request, f'Student {student.student_name} ({student.studentID}) registered successfully for Semester 1 with nominal roll checked.')
            return redirect('cambridge:receptionist_dashboard')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = StudentRegistrationForm()
    
    return render(request, 'cambridge/receptionist_student_form.html', {
        'form': form, 
        'is_create': True
    })


@receptionist_required
def student_update(request, student_id):
    """Update student details and optionally assign/update units for a semester."""
    student = get_object_or_404(Student, pk=student_id)
    if request.method == 'POST':
        form = StudentUpdateForm(request.POST, instance=student)
        if form.is_valid():
            form.save()
            messages.success(request, f'Student {student.student_name} updated successfully.')
            return redirect('cambridge:student_update', student_id=student.id)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = StudentUpdateForm(instance=student, course_initial=student.course)
    return render(request, 'cambridge/receptionist_student_form.html', {'form': form, 'student': student, 'is_create': False})


@receptionist_required
def reports(request):
    """Generate reports filtered by course (program), admission date (approx), semester, and courses/units."""
    results = None
    if request.method == 'POST':
        form = ReportsFilterForm(request.POST)
        if form.is_valid():
            results = form.filter_queryset()
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ReportsFilterForm()
    return render(request, 'cambridge/receptionist_reports.html', {'form': form, 'results': results})



