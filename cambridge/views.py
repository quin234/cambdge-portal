# Change password view for students
from django.views.decorators.csrf import csrf_protect

@csrf_protect
def change_password(request):
    student = get_logged_in_student(request)
    if not student:
        return redirect('cambridge:login')

    password_change_success = False
    password_change_error = None
    if request.method == 'POST':
        new_password = request.POST.get('new_password', '').strip()
        if not new_password:
            password_change_error = 'Password cannot be empty.'
        elif len(new_password) < 3:
            password_change_error = 'Password must be at least 3 characters.'
        elif len(new_password) > 100:
            password_change_error = 'Password too long.'
        else:
            student.password = new_password
            student.save()
            password_change_success = True

    # Render dashboard with password change feedback
    # Reuse dashboard context for consistency
    response = dashboard(request)
    if hasattr(response, 'context_data'):
        response.context_data['password_change_success'] = password_change_success
        response.context_data['password_change_error'] = password_change_error
        return response
    # If dashboard returns a rendered template (not a TemplateResponse), patch context manually
    from django.template.response import TemplateResponse
    if isinstance(response, TemplateResponse):
        response.context_data['password_change_success'] = password_change_success
        response.context_data['password_change_error'] = password_change_error
        return response
    # Fallback: render dashboard.html with extra context
    return render(request, 'cambridge/dashboard.html', {
        'password_change_success': password_change_success,
        'password_change_error': password_change_error
    })
from inspect import Signature
from django.shortcuts import render, redirect,get_object_or_404
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.conf import settings
from .models import Course, Club, ClubJoinRequest, ClubMembership, Student, Unit, Result, Fee, HostelBooking, Teacher, TeacherUnitAssignment, CourseUnit, SystemSettings
from django.contrib.auth import authenticate
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Q
# from reportlab.lib import Image

# Custom login view for Student

def login_view(request):
    if request.method == 'POST':
        studentID = request.POST.get('username')
        password = request.POST.get('password')  # Plain text password
        
        # Try to authenticate with the custom backend
        student = authenticate(request, studentID=studentID, password=password)
        
        if student is not None:
            # Use Django's session to track login
            request.session['student_id'] = student.id
            messages.success(request, f'Welcome back, {student.student_name}!')
            return redirect('cambridge:dashboard')
        else:
            messages.error(request, 'Invalid Admission Number or password. Please try again.')
    
    return render(request, 'cambridge/login.html')

def landing(request):
    """Public landing page for Voi City Campus Students Portal"""
    # Provide courses for registration dropdown
    courses = Course.objects.all().order_by('course_name')
    return render(request, 'cambridge/landing.html', { 'courses': courses, 'public_page': True })

from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from .models import StudentRegistration

@csrf_protect
@require_http_methods(["POST"])
def register_student(request):
    """Handle public student registration submissions from the landing page."""
    full_name = (request.POST.get('full_name') or '').strip()
    gender = (request.POST.get('gender') or '').strip()
    phone_number = (request.POST.get('phone_number') or '').strip()
    location = (request.POST.get('location') or '').strip()
    course_value = (request.POST.get('course') or '').strip()
    kcse_grade = (request.POST.get('kcse_grade') or '').strip() or 'None'

    errors = []
    if not full_name:
        errors.append('Full Name is required.')
    if not gender:
        errors.append('Gender is required.')
    if not phone_number:
        errors.append('Phone Number is required.')
    if not location:
        errors.append('Location is required.')
    if not course_value:
        errors.append('Course is required.')

    # Normalize course to a display name string; accept either code or name
    course_name = course_value
    try:
        # Try lookup by course_code first
        course_obj = Course.objects.filter(course_code=course_value).first()
        if not course_obj:
            # Fallback: lookup by course_name
            course_obj = Course.objects.filter(course_name=course_value).first()
        if course_obj:
            course_name = course_obj.course_name
    except Exception:
        pass

    if errors:
        for e in errors:
            messages.error(request, e)
        return redirect('cambridge:landing')

    # Save registration
    StudentRegistration.objects.create(
        full_name=full_name,
        phone_number=phone_number,
        gender=gender,
        location=location,
        course=course_name,
        kcse_grade=kcse_grade or 'None'
    )

    messages.success(request, 'Thank you for registering! Your application has been received.')
    return redirect('cambridge:landing')

def logout_view(request):
    logout(request)
    if 'student_id' in request.session:
        del request.session['student_id']
    messages.success(request, 'You have been successfully logged out.')
    return redirect('cambridge:login')

def get_logged_in_student(request):
    student_id = request.session.get('student_id')
    if student_id:
        try:
            return Student.objects.get(id=student_id)
        except Student.DoesNotExist:
            return None
    return None

def calculate_overall_grade(average_percentage):
    """Calculate overall grade based on average percentage"""
    if average_percentage > 74:
        return "Distinction"
    elif average_percentage > 64:
        return "Credit"
    elif average_percentage > 49:
        return "Pass"
    else:
        return "Fail"

def dashboard(request):
    student = get_logged_in_student(request)
    if not student:
        return redirect('cambridge:login')

    # Get current term 
    current_term = student.current_semester
    # Get fee information for current term
    try:
        fee_info = Fee.objects.get(
            student=student,
            term=current_term
        )
    except Fee.DoesNotExist:
        fee_info = None


    # Always get the latest balance from finance_web
    from finance_web.models import Payment, ProgramFee, OtherCharges
    from decimal import Decimal
    from django.db.models import Sum
    # Total paid
    total_paid = Payment.objects.filter(student=student).aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
    # Total billed: sum of ProgramFee up to current semester + OtherCharges
    total_billed = ProgramFee.objects.filter(
        admission_type=student.admission_type,
        term_number__lte=student.current_semester
    ).aggregate(total=Sum('total_fee_amount'))['total'] or Decimal('0.00')
    other_charges = OtherCharges.objects.filter(admission=student).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_billed += other_charges
    balance = total_billed - total_paid

    # Get hostel booking information for current term
    try:
        hostel_booking = HostelBooking.objects.get(
            student=student,
            # term=current_term
        )
    except HostelBooking.DoesNotExist:
        hostel_booking = None
    
    

    # Get all results for the student with related unit data
    all_results = Result.objects.filter(studentID=student).select_related('unit').order_by('-semester', 'unit__unit_code')
    
    # Get all unique semesters for this student
    semesters = Result.objects.filter(studentID=student).order_by('-semester').values_list('semester', flat=True).distinct()
    semesters = list(semesters)
    
    # Get selected semester from request or use most recent
    selected_semester = request.GET.get('semester')
    if not selected_semester and semesters:
        selected_semester = semesters[0]  # Most recent by default

    # Get results for the selected semester
    results = Result.objects.filter(studentID=student, semester=selected_semester).select_related('unit') if selected_semester else []

    # Calculate average marks as percentage and overall grade
    if results:
        total_marks = sum(r.total_marks for r in results)
        average_percentage = round(total_marks / results.count(), 2)
        overall_grade = calculate_overall_grade(average_percentage)
    else:
        average_percentage = 0
        overall_grade = "N/A"

    # Academic years removed from system
    academic_years = []
    
    # Get student's course units grouped by semester
    def get_current_semester_number(current_semester):
        """Get current semester number (already an integer)"""
        return current_semester
    
    current_semester_num = get_current_semester_number(student.current_semester)
    
    # Get all course units for the student's course
    course_units = CourseUnit.objects.filter(course=student.course).select_related('unit').order_by('semester_offered', 'unit__unit_code')
    
    # Group units by semester
    units_by_semester = {}
    for course_unit in course_units:
        semester = course_unit.semester_offered or 'Semester 1'  # Default if not specified
        if semester not in units_by_semester:
            units_by_semester[semester] = []
        units_by_semester[semester].append(course_unit)
    
    # Filter to only include semesters up to current semester
    filtered_units_by_semester = {}
    for semester, units in units_by_semester.items():
        # Extract semester number for comparison
        try:
            semester_num = int(semester.split()[-1])
            if semester_num <= current_semester_num:
                filtered_units_by_semester[semester] = units
        except (ValueError, IndexError):
            # If semester format is not standard, include it
            filtered_units_by_semester[semester] = units

    # Get system settings for nominal roll signing
    system_settings = SystemSettings.get_settings()

    
    # Check if student can register for next semester
    def can_register_next_semester(student, settings):
        """Check if student can register for next semester"""
        if not settings.nominal_roll_signing_enabled:
            return False
        
        if student.has_registered_next_semester:
            return False
        
        # Check if student has reached max semester limit
        current_semester = get_current_semester_number(student.current_semester)
        if current_semester >= settings.max_semester_limit:
            return False
        
        return True
    
    can_register = can_register_next_semester(student, system_settings)
    
    # Lecturer Evaluation Section
    from .forms import LecturerEvaluationForm
    from .models import LecturerEvaluation, RegisteredUnits
    evaluation_form = None
    evaluation_submitted = False
    evaluation_message = None
    remaining_lecturers = Teacher.objects.none()
    if student:
        evaluation_submitted = False
        evaluation_message = None
        # Get all lecturer IDs already evaluated by this student
        evaluated_lecturer_ids = set(LecturerEvaluation.objects.filter(student=student).values_list('lecturer_id', flat=True))
        # Only show lecturers not yet evaluated
        remaining_lecturers = Teacher.objects.exclude(id__in=evaluated_lecturer_ids)

    # Registered units (use a separate variable name so we don't clobber result semesters)
    registered_semesters = RegisteredUnits.objects.filter(student=student).order_by('-semester').values_list('semester', flat=True).distinct()
    registered_semesters = list(registered_semesters)

    # For the dashboard, show registered units for the student's current semester
    reg_selected_semester = student.current_semester
    registered_units_qs = RegisteredUnits.objects.filter(student=student, semester=reg_selected_semester).order_by('unit_code')

    # Map course units to is_core for display
    course_units_for_registration = CourseUnit.objects.filter(course=student.course).select_related('unit')
    unit_types = {cu.unit.unit_code: cu.is_core for cu in course_units_for_registration}

    registered_units = list(registered_units_qs)
    for ru in registered_units:
        code = getattr(ru, 'unit_code', None)
        ru.is_core = unit_types.get(code, True)

    total_units = len(registered_units)
    core_units = len([u for u in registered_units if getattr(u, 'is_core', True)])
    elective_units = total_units - core_units

    # Build full dashboard context (keep result-semesters in `semesters` and registered semesters separate)
    dashboard_context = {
        # Basic student info expected by the template
        'student': student,
        'user_name': student.student_name,
        'student_id': student.studentID,
        'course_name': getattr(student.course, 'course_name', None),
        'course_code': getattr(student.course, 'course_code', None),
        'current_semester': student.current_semester,
        'duration': student.duration,
        'student_contact': student.student_contact,
        'county': student.county,

        # Financial & hostel info
        'fee_info': fee_info,
        'balance': balance,
        'hostel_booking': hostel_booking,

        # Results & semesters
        'all_results': all_results,
        'results': results,
        'selected_semester': selected_semester,
        'semesters': semesters,
        'average_percentage': average_percentage,
        'overall_grade': overall_grade,

        # Academic/program info
        'academic_years': academic_years,
        'units_by_semester': filtered_units_by_semester,

        # System/settings flags
        'system_settings': system_settings,
        'nominal_roll_enabled': getattr(system_settings, 'nominal_roll_signing_enabled', False),
        'can_register_next_semester': can_register,
        'has_registered_next_semester': getattr(student, 'has_registered_next_semester', False),

        # Evaluation UI
        'evaluation_form': evaluation_form,
        'evaluation_submitted': evaluation_submitted,
        'evaluation_message': evaluation_message,
        'remaining_lecturers': remaining_lecturers,

        # Registered units info
        'registered_units': registered_units,
        'registered_semesters': registered_semesters,
        'reg_selected_semester': reg_selected_semester,
        'total_units': total_units,
        'core_units': core_units,
        'elective_units': elective_units,
    }
    return render(request, 'cambridge/dashboard.html', dashboard_context)


def student_results_print(request):
    """Render printable student results for a selected semester."""
    student = get_logged_in_student(request)
    if not student:
        return redirect('cambridge:login')

    # Get all available semesters for this student (most recent first)
    semesters = Result.objects.filter(studentID=student).order_by('-semester').values_list('semester', flat=True).distinct()
    semesters = list(semesters)

    # Determine selected semester from querystring or default to most recent
    selected_semester = request.GET.get('semester')
    if not selected_semester and semesters:
        selected_semester = semesters[0]

    # Fetch results for the selected semester
    results = Result.objects.filter(studentID=student, semester=selected_semester).select_related('unit') if selected_semester else []

    # Compute average percentage and overall grade
    if results:
        total_marks = sum(r.total_marks for r in results)
        average_percentage = round(total_marks / results.count(), 2)
        overall_grade = calculate_overall_grade(average_percentage)
    else:
        average_percentage = 0
        overall_grade = "N/A"

    context = {
        'student': student,
        'results': results,
        'selected_semester': selected_semester,
        'average_percentage': average_percentage,
        'overall_grade': overall_grade,
        'semesters': semesters,
    }
    return render(request, 'cambridge/student_results_print.html', context)


def student_registered_units_print(request):
    """Render printable list of registered units for the logged-in student and selected semester.
    This view is intentionally tolerant of multiple login approaches used in the project: it
    first attempts to use request.user.student, then falls back to Student lookup by user or
    the session helper `get_logged_in_student`.
    """
    # Try to resolve student from request.user first, then fall back to session-based helper
    student = None
    user = getattr(request, 'user', None)
    if user and hasattr(user, 'is_authenticated') and user.is_authenticated:
        # Common pattern: user.student reverse OneToOne relationship
        student = getattr(user, 'student', None)
        if student is None:
            # Try a query in case the relation isn't named 'student'
            try:
                student = Student.objects.filter(user=user).first()
            except Exception:
                student = None

    if not student:
        student = get_logged_in_student(request)

    if not student:
        return redirect('cambridge:login')

    # Gather available semesters from RegisteredUnits
    from .models import RegisteredUnits
    semesters = RegisteredUnits.objects.filter(student=student).order_by('-semester').values_list('semester', flat=True).distinct()
    semesters = list(semesters)

    # For this printable view always use the student's current semester
    # (RegisteredUnits.semester is stored as an integer)
    selected_semester = student.current_semester

    # Fetch registered units for the student and semester
    if selected_semester is not None:
        # RegisteredUnits stores unit_code as a plain field (no FK named 'unit'),
        # so order by the unit_code field and avoid select_related.
        registered_units_qs = RegisteredUnits.objects.filter(student=student, semester=selected_semester).order_by('unit_code')
    else:
        registered_units_qs = RegisteredUnits.objects.none()

    # Map course units to is_core for display
    course_units = CourseUnit.objects.filter(course=student.course).select_related('unit')
    unit_types = {cu.unit.unit_code: cu.is_core for cu in course_units}

    # Evaluate queryset and attach transient is_core attribute for template usage
    registered_units = list(registered_units_qs)
    for ru in registered_units:
        code = getattr(ru, 'unit_code', None) or (getattr(getattr(ru, 'unit', None), 'unit_code', None))
        ru.is_core = unit_types.get(code, True)

    # Summary counts
    total_units = len(registered_units)
    core_units = len([u for u in registered_units if getattr(u, 'is_core', True)])
    elective_units = total_units - core_units

    context = {
        'student': student,
        'registered_units': registered_units,
        'selected_semester': selected_semester,
        'total_units': total_units,
        'core_units': core_units,
        'elective_units': elective_units,
        'semesters': semesters,
    }
    return render(request, 'cambridge/student_registered_units_print.html', context)


# The download_registered_units_pdf view has been removed and all references should be cleaned from templates/urls.

def courses(request):
    
    student = get_logged_in_student(request)
    if not student:
        return redirect('cambridge:login')
    else:
    # course_list = Course.objects.all()
#     context = {
#         'courses': course_list,
#         'user_name': student.student_name,
#         'student_id': student.studentID,
#     }
        return render(request, 'cambridge/dashboard.html')

def update_hostel_booking(request):
    if request.method == 'POST':
        student = get_logged_in_student(request)
        if not student:
            return JsonResponse({'success': False, 'message': 'Not authenticated'})
        
        current_term = student.current_semester
        
        # Parse inputs
        is_booked = request.POST.get('is_booked') == 'true'
        policy_accepted = request.POST.get('policy_accepted') == 'true'

        # If the student is trying to book (is_booked=True), prevent duplicate bookings
        if is_booked:
            already_booked = HostelBooking.objects.filter(student=student, is_booked=True).exists()
            if already_booked:
                return JsonResponse({'success': False, 'message': 'You have already booked a hostel'})

            # Create a new booking record for this term/student
            hostel_booking = HostelBooking.objects.create(
                student=student,
                term=current_term,
                is_booked=True,
                confirmation_policy_accepted=policy_accepted,
                booking_date=timezone.now()
            )

            return JsonResponse({'success': True, 'message': 'Booked successfully'})

        # Cancellation/unbooking via this endpoint is not allowed from the UI
        if not is_booked:
            return JsonResponse({'success': False, 'message': 'Unbooking is not allowed'})
    
    return JsonResponse({'success': False, 'message': 'Invalid request method'})

# New views for teacher unit management and student retrieval

def get_students_for_unit(request):
    """
    API endpoint to get students registered in a course for a specific unit.
    This helps teachers when entering marks for a specific unit.
    """
    if request.method == 'GET':
        unit_code = request.GET.get('unit_code')
        course_code = request.GET.get('course_code')
        semester = request.GET.get('semester')
        
        if not unit_code:
            return JsonResponse({'error': 'Unit code is required'}, status=400)
        
        try:
            unit = Unit.objects.get(unit_code=unit_code)
        except Unit.DoesNotExist:
            return JsonResponse({'error': 'Unit not found'}, status=404)
        
        # Get students based on course and unit
        students_query = Student.objects.all()
        
        if course_code:
            try:
                course = Course.objects.get(course_code=course_code)
                students_query = students_query.filter(course=course)
            except Course.DoesNotExist:
                return JsonResponse({'error': 'Course not found'}, status=404)
        
        # Get students who have this unit in their course
        if course_code:
            # If course is specified, get students from that course who have this unit
            course_unit_students = students_query.filter(
                course__courseunit__unit=unit
            ).distinct()
        else:
            # If no course specified, get all students from courses that have this unit
            course_unit_students = students_query.filter(
                course__courseunit__unit=unit
            ).distinct()
        
        # Only include students who are actually enrolled in courses with this unit
        final_students = course_unit_students
        
        # Get students who already have results for this unit (optional filter)
        if semester:
            students_with_results = Result.objects.filter(
                unit=unit,
                semester=semester
            ).values_list('studentID__id', flat=True)
            
            # Combine both queries
            final_students = course_unit_students.filter(
                Q(id__in=students_with_results) | Q(id__in=course_unit_students.values_list('id', flat=True))
            ).distinct()
        else:
            final_students = course_unit_students
        
        students_data = []
        for student in final_students:
            # Check if student already has a result for this unit
            existing_result = None
            if semester:
                try:
                    existing_result = Result.objects.get(
                        studentID=student,
                        unit=unit,
                        semester=semester
                    )
                except Result.DoesNotExist:
                    pass
            
            students_data.append({
                'student_id': student.studentID,
                'student_name': student.student_name,
                'course_code': student.course.course_code,
                'course_name': student.course.course_name,
                'existing_marks': existing_result.total_marks if existing_result else None,
                'existing_grade': existing_result.grade if existing_result else None,
                'has_result': existing_result is not None
            })
        
        return JsonResponse({
            'unit_code': unit_code,
            'unit_name': unit.unit_name,
            'students': students_data,
            'total_students': len(students_data)
        })
    
    return JsonResponse({'error': 'Invalid request method'}, status=405)

def get_teacher_assignments(request):
    """
    API endpoint to get teacher assignments for a specific unit or teacher.
    """
    if request.method == 'GET':
        teacher_id = request.GET.get('teacher_id')
        unit_code = request.GET.get('unit_code')
        semester = request.GET.get('semester')
        
        assignments_query = TeacherUnitAssignment.objects.select_related('teacher', 'unit')
        
        if teacher_id:
            assignments_query = assignments_query.filter(teacher__teacher_id=teacher_id)
        
        if unit_code:
            assignments_query = assignments_query.filter(unit__unit_code=unit_code)
        
        if semester:
            assignments_query = assignments_query.filter(semester=semester)
        
        assignments_data = []
        for assignment in assignments_query:
            assignments_data.append({
                'teacher_id': assignment.teacher.teacher_id,
                'teacher_name': assignment.teacher.teacher_name,
                'unit_code': assignment.unit.unit_code,
                'unit_name': assignment.unit.unit_name,
                'semester': assignment.semester,
                'is_active': assignment.is_active,
                'assigned_date': assignment.assigned_date.isoformat() if assignment.assigned_date else None
            })
        
        return JsonResponse({
            'assignments': assignments_data,
            'total_assignments': len(assignments_data)
        })
    
    return JsonResponse({'error': 'Invalid request method'}, status=405)
# Define a function for getting average grade for a student for each unit
def get_student_unit_grade(student_id, unit_id,results):
    """
    Helper function to get the average grade for a student in a specific unit.
    we need the loged in student and the unit id
    result for each unit
    calculate the grade marks for the unit
    75>="A", 65>="B", 50>="C", 40>="D", <40="E"
    marks for each unit is from the database
    """
    unit_results = [r for r in results if r.unit.id == unit_id]
    if not unit_results:
        return None  
    # No results for this unit





def get_course_units(request):
    """
    API endpoint to get units for a specific course.
    """
    if request.method == 'GET':
        course_code = request.GET.get('course_code')
        
        if not course_code:
            return JsonResponse({'error': 'Course code is required'}, status=400)
        
        try:
            course = Course.objects.get(course_code=course_code)
        except Course.DoesNotExist:
            return JsonResponse({'error': 'Course not found'}, status=404)
        
        course_units = CourseUnit.objects.filter(course=course).select_related('unit')
        
        units_data = []
        for course_unit in course_units:
            units_data.append({
                'unit_code': course_unit.unit.unit_code,
                'unit_name': course_unit.unit.unit_name,
                'is_core': course_unit.is_core,
                'semester_offered': course_unit.semester_offered
            })
        
        return JsonResponse({
            'course_code': course_code,
            'course_name': course.course_name,
            'units': units_data,
            'total_units': len(units_data),
            'core_units': len([u for u in units_data if u['is_core']]),
            'elective_units': len([u for u in units_data if not u['is_core']])
        })
    
    return JsonResponse({'error': 'Invalid request method'}, status=405)


def fetch_course_units(request):
    """
    AJAX endpoint: returns units for a selected course grouped by semester as JSON.
    Query params: course_code (required), only_mine (optional: 1/0)
    """
    if request.method != 'GET':
        return JsonResponse({'success': False, 'message': 'Invalid request method'}, status=405)

    course_code = request.GET.get('course_code') or request.GET.get('course')
    only_mine = request.GET.get('only_mine') in ('1', 'true', 'on', 'yes')

    if not course_code:
        return JsonResponse({'success': False, 'message': 'Course code is required'}, status=400)

    try:
        course = Course.objects.get(course_code=course_code)
    except Course.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Course not found'}, status=404)

    # Load course units and group by semester_offered
    course_units = CourseUnit.objects.filter(course=course).select_related('unit').order_by('semester_offered', 'unit__unit_code')

    # Try to resolve teacher from session if present (to flag assigned units)
    teacher = None
    teacher_id = request.session.get('teacher_id')
    if teacher_id:
        try:
            teacher = Teacher.objects.get(id=teacher_id, is_active=True)
        except Exception:
            teacher = None

    teacher_assigned_unit_codes = set()
    if teacher:
        teacher_assigned_unit_codes = set(TeacherUnitAssignment.objects.filter(teacher=teacher, is_active=True).values_list('unit__unit_code', flat=True))

    groups = {}
    for cu in course_units:
        sem = cu.semester_offered or 'Not specified'
        is_assigned = cu.unit.unit_code in teacher_assigned_unit_codes
        if only_mine and not is_assigned:
            continue
        groups.setdefault(sem, []).append({
            'unit_code': cu.unit.unit_code,
            'unit_name': cu.unit.unit_name,
            'is_core': cu.is_core,
            'semester_offered': cu.semester_offered,
            'is_assigned': is_assigned,
        })

    # Convert groups into ordered list
    group_list = []
    for sem, units in groups.items():
        group_list.append({'semester': sem, 'units': units})

    return JsonResponse({
        'success': True,
        'course_code': course.course_code,
        'course_name': course.course_name,
        'groups': group_list,
    })

def get_units_courses(request):
    """
    API endpoint to get courses for a specific unit.
    """
    if request.method == 'GET':
        unit_code = request.GET.get('unit')
        
        if not unit_code:
            return JsonResponse({'error': 'Unit code is required'}, status=400)
        
        try:
            unit = Unit.objects.get(unit_code=unit_code)
        except Unit.DoesNotExist:
            return JsonResponse({'error': 'Unit not found'}, status=404)
        
        course_units = CourseUnit.objects.filter(unit=unit).select_related('course')
        
        courses_data = []
        for course_unit in course_units:
            courses_data.append({
                'course_code': course_unit.course.course_code,
                'course_name': course_unit.course.course_name,
                'is_core': course_unit.is_core,
                'semester_offered': course_unit.semester_offered
            })
        
        return JsonResponse({
            'success': True,
            'unit_code': unit_code,
            'unit_name': unit.unit_name,
            'courses': courses_data,
            'total_courses': len(courses_data)
        })
    
    return JsonResponse({'error': 'Invalid request method'}, status=405)


def register_next_semester(request):
    """Handle next semester registration for students"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Invalid request method'})
    
    student = get_logged_in_student(request)
    if not student:
        return JsonResponse({'success': False, 'message': 'Not authenticated'})
    

    
    # Validate if registration is enabled
    system_settings = SystemSettings.get_settings()
    if not system_settings.nominal_roll_signing_enabled:
        return JsonResponse({'success': False, 'message': 'Youre late for Semester Registration Please visit the Registrar'})
    
    # Check if student has already registered
    if student.has_registered_next_semester:
        return JsonResponse({'success': False, 'message': 'You have already registered for the next semester'})
    
    # Check if student has reached max semester limit
    def get_current_semester_number(current_semester):
        """Get current semester number (already an integer)"""
        return current_semester
    
    current_semester = get_current_semester_number(student.current_semester)
    if current_semester >= system_settings.max_semester_limit:
        return JsonResponse({'success': False, 'message': f'You have reached the maximum semester limit of {system_settings.max_semester_limit}'})
    
    try:
        # Update student's current semester to next semester
        next_semester = current_semester + 1
        student.current_semester = next_semester
        student.has_registered_next_semester = True
        student.next_semester_registration_date = timezone.now()
        student.save()
        
    
        return JsonResponse({
            'success': True, 
            'message': f'Successfully registered for Semester {next_semester}. Welcome to your new semester!',
            'new_semester': next_semester
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'Error registering for next semester: {str(e)}'})


def debug_teacher_assignments(request):
    """
    Debug view to check teacher unit assignments
    """
    if request.method == 'GET':
        teacher_id = request.GET.get('teacher_id')
        
        if not teacher_id:
            return JsonResponse({'error': 'Teacher ID is required'}, status=400)
        
        try:
            teacher = Teacher.objects.get(teacher_id=teacher_id)
        except Teacher.DoesNotExist:
            return JsonResponse({'error': 'Teacher not found'}, status=404)
        
        # Get units from ManyToManyField
        many_to_many_units = list(teacher.units.values('unit_code', 'unit_name'))
        
        # Get units from TeacherUnitAssignment
        assignment_units = list(teacher.teacherunitassignment_set.filter(
            is_active=True
        ).select_related('unit').values(
            'unit__unit_code', 
            'unit__unit_name', 
            'semester', 
    
        ))
        
        return JsonResponse({
            'teacher_id': teacher_id,
            'teacher_name': teacher.teacher_name,
            'many_to_many_units': many_to_many_units,
            'assignment_units': assignment_units,
            'many_to_many_count': len(many_to_many_units),
            'assignment_count': len(assignment_units)
        })
    
    return JsonResponse({'error': 'Invalid request method'}, status=405)

def clubs(request):
    """
    Display all clubs with proper error handling and user context.
    Supports both template rendering and JSON API responses.
    Includes status information for each club based on user's relationship.
    """
    student = get_logged_in_student(request)
    if not student:
        return redirect('cambridge:login')
    
    try:
        # Get all clubs with error handling
        club_list = Club.objects.all().order_by('name')
        
        # Get user's club relationships
        user_join_requests = ClubJoinRequest.objects.filter(student=student).select_related('club')
        user_memberships = ClubMembership.objects.filter(student=student, is_active=True).select_related('club')
        
        # Create lookup dictionaries for efficient status checking
        pending_requests = {req.club_id: req for req in user_join_requests.filter(status='pending')}
        accepted_requests = {req.club_id: req for req in user_join_requests.filter(status='accepted')}
        rejected_requests = {req.club_id: req for req in user_join_requests.filter(status='rejected')}
        memberships = {mem.club_id: mem for mem in user_memberships}
        leave_requests = {}  # Not used in new system
        
        # Check if this is an API request
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            clubs_data = []
            for club in club_list:
                # Determine user's status with this club
                status = 'not_involved'
                status_info = {}
                
                if club.id in memberships:
                    status = 'member'
                    membership = memberships[club.id]
                    status_info = {
                        'joined_at': membership.joined_at.isoformat(),
                        'is_active': membership.is_active
                    }
                elif club.id in pending_requests:
                    status = 'pending_request'
                    request_obj = pending_requests[club.id]
                    status_info = {
                        'request_id': request_obj.id,
                        'created_at': request_obj.created_at.isoformat(),
                        'interest_reason': request_obj.interest_reason
                    }
                elif club.id in accepted_requests:
                    status = 'accepted_pending_membership'
                    request_obj = accepted_requests[club.id]
                    status_info = {
                        'request_id': request_obj.id,
                        'accepted_at': request_obj.reviewed_at.isoformat() if request_obj.reviewed_at else None
                    }
                elif club.id in rejected_requests:
                    status = 'rejected'
                    request_obj = rejected_requests[club.id]
                    status_info = {
                        'request_id': request_obj.id,
                        'rejected_at': request_obj.reviewed_at.isoformat() if request_obj.reviewed_at else None,
                        'review_notes': request_obj.review_notes
                    }
                elif club.id in leave_requests:
                    status = 'leave_request_pending'
                    leave_req = leave_requests[club.id]
                    status_info = {
                        'leave_request_id': leave_req.id,
                        'created_at': leave_req.created_at.isoformat(),
                        'leave_reason': leave_req.leave_reason
                    }
                
                clubs_data.append({
                    'id': club.id,
                    'name': club.name,
                    'description': club.description,
                    'logo_url': club.logo.url if club.logo else None,
                    'status': status,
                    'status_info': status_info
                })
            
            return JsonResponse({
                'success': True,
                'clubs': clubs_data,
                'total_clubs': len(clubs_data),
                'student_id': student.studentID,
                'student_name': student.student_name,
                'user_memberships': len(memberships),
                'pending_requests': len(pending_requests)
            })
        
        # Get student's active memberships for display
        active_memberships = student.get_active_club_memberships()
        pending_requests_list = student.get_pending_club_requests()
        
        # Check if student has reached single club limit
        has_single_club_limit = active_memberships.count() >= 1
        
        # Template rendering with enhanced context
        context = {
            'clubs': club_list,
            'user_name': student.student_name,
            'student_id': student.studentID,
            'pending_requests': pending_requests,
            'accepted_requests': accepted_requests,
            'rejected_requests': rejected_requests,
            'memberships': memberships,
            'leave_requests': leave_requests,
            'active_memberships': active_memberships,
            'pending_requests_list': pending_requests_list,
            'membership_count': student.get_club_membership_count(),
            'has_single_club_limit': has_single_club_limit,
        }
        return render(request, 'cambridge/students_clubs.html', context)
        
    except Exception as e:
        # Log the error (in production, use proper logging)
        print(f"Error in clubs view: {str(e)}")
        
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': False,
                'error': 'Failed to retrieve clubs',
                'message': 'An error occurred while fetching clubs. Please try again later.'
            }, status=500)
        
        # For template requests, show error message
        messages.error(request, 'Failed to load clubs. Please try again later.')
        return render(request, 'cambridge/students_clubs.html', {
            'clubs': [],
            'user_name': student.student_name,
            'student_id': student.studentID,
        })

# def join_club(request, club_id):
#     student = get_logged_in_student(request)
#     if not student:
#         return redirect('cambridge:login')

#     club = get_object_or_404(Club, id=club_id)

#     if request.method == 'POST':
#         interest_reason = request.POST.get('interest_reason')
#         if interest_reason:
#             # Create a new join request
#             ClubJoinRequest.objects.create(
#                 student=student,
#                 club=club,
#                 interest_reason=interest_reason
#             )
#             messages.success(request, f'Your request to join {club.name} has been submitted.')
#             return redirect('cambridge:students_clubs')
#         else:
#             messages.error(request, 'Please provide a reason for joining.')

#     return redirect('cambridge:students_clubs')

def join_club(request, club_id):
    """
    Handle user registration to a club with comprehensive validation and error handling.
    Prevents duplicate registrations and validates both club and user existence.
    """
    # Validate student authentication
    student = get_logged_in_student(request)
    if not student:
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': False,
                'error': 'Authentication required',
                'message': 'You must be logged in to join a club.'
            }, status=401)
        return redirect('cambridge:login')

    # Validate club existence
    try:
        club = Club.objects.get(id=club_id)
    except Club.DoesNotExist:
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': False,
                'error': 'Club not found',
                'message': 'The requested club does not exist.'
            }, status=404)
        messages.error(request, 'The requested club does not exist.')
        return redirect('cambridge:students_clubs')

    # Only handle POST requests for joining
    if request.method != 'POST':
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': False,
                'error': 'Invalid request method',
                'message': 'Only POST requests are allowed for joining clubs.'
            }, status=405)
        messages.error(request, 'Invalid request method.')
        return redirect('cambridge:students_clubs')

    try:
        # Validate and sanitize input
        interest_reason = request.POST.get('interest_reason', '').strip()
        
        # Validate interest reason
        if not interest_reason:
            if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
                return JsonResponse({
                    'success': False,
                    'error': 'Validation error',
                    'message': 'Please provide a reason for joining the club.'
                }, status=400)
            messages.error(request, 'Please provide a reason for joining.')
            return redirect('cambridge:students_clubs')
        
        # Check minimum length
        if len(interest_reason) < 10:
            if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
                return JsonResponse({
                    'success': False,
                    'error': 'Validation error',
                    'message': 'Please provide a more detailed reason (at least 10 characters).'
                }, status=400)
            messages.error(request, 'Please provide a more detailed reason (at least 10 characters).')
            return redirect('cambridge:students_clubs')
        
        # Check maximum length
        if len(interest_reason) > 1000:
            if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
                return JsonResponse({
                    'success': False,
                    'error': 'Validation error',
                    'message': 'Reason is too long (maximum 1000 characters).'
                }, status=400)
            messages.error(request, 'Reason is too long (maximum 1000 characters).')
            return redirect('cambridge:students_clubs')

        # Check if student is already enrolled in any club (single club restriction)
        existing_membership = ClubMembership.objects.filter(
            student=student,
            is_active=True
        ).first()
        
        if existing_membership:
            if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
                return JsonResponse({
                    'success': False,
                    'error': 'Single club restriction',
                    'message': 'You can only belong to one club.',
                    'current_club': existing_membership.club.name
                }, status=403)
            messages.warning(request, 'You can only belong to one club.')
            return redirect('cambridge:students_clubs')

        # Check for duplicate registration
        existing_request = ClubJoinRequest.objects.filter(
            student=student,
            club=club
        ).first()
        
        if existing_request:
            if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
                return JsonResponse({
                    'success': False,
                    'error': 'Duplicate request',
                    'message': f'You have already submitted a request to join {club.name}.',
                    'existing_request': {
                        'id': existing_request.id,
                        'created_at': existing_request.created_at.isoformat(),
                        'interest_reason': existing_request.interest_reason
                    }
                }, status=409)
            messages.warning(request, f'You have already submitted a request to join {club.name}.')
            return redirect('cambridge:students_clubs')

        # Create new join request with better error handling
        try:
            join_request = ClubJoinRequest.objects.create(
                student=student,
                club=club,
                interest_reason=interest_reason
            )
        except Exception as db_error:
            # Handle database constraint violations
            if 'UNIQUE constraint failed' in str(db_error) or 'Duplicate entry' in str(db_error):
                if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
                    return JsonResponse({
                        'success': False,
                        'error': 'Duplicate request',
                        'message': f'You have already submitted a request to join {club.name}.'
                    }, status=409)
                messages.warning(request, f'You have already submitted a request to join {club.name}.')
                return redirect('cambridge:students_clubs')
            else:
                # Re-raise other database errors
                raise db_error
        
        # Success response
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': True,
                'message': f'Your request to join {club.name} has been submitted successfully.',
                'join_request': {
                    'id': join_request.id,
                    'club_name': club.name,
                    'created_at': join_request.created_at.isoformat(),
                    'interest_reason': join_request.interest_reason
                }
            })
        
        messages.success(request, f'Your request to join {club.name} has been submitted successfully.')
        return redirect('cambridge:students_clubs')

    except Exception as e:
        # Log the error (in production, use proper logging)
        print(f"Error in join_club view: {str(e)}")
        
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': False,
                'error': 'Server error',
                'message': 'An error occurred while processing your request. Please try again later.'
            }, status=500)
        
        messages.error(request, 'An error occurred while processing your request. Please try again later.')
        return redirect('cambridge:students_clubs')


def leave_club(request, club_id):
    """
    Handle user requests to leave a club with written notice to club patron.
    """
    # Validate student authentication
    student = get_logged_in_student(request)
    if not student:
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': False,
                'error': 'Authentication required',
                'message': 'You must be logged in to leave a club.'
            }, status=401)
        return redirect('cambridge:login')

    # Validate club existence
    try:
        club = Club.objects.get(id=club_id)
    except Club.DoesNotExist:
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': False,
                'error': 'Club not found',
                'message': 'The requested club does not exist.'
            }, status=404)
        messages.error(request, 'The requested club does not exist.')
        return redirect('cambridge:students_clubs')

    # Check if user is a member of the club
    try:
        membership = ClubMembership.objects.get(student=student, club=club, is_active=True)
    except ClubMembership.DoesNotExist:
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': False,
                'error': 'Not a member',
                'message': 'You are not a member of this club.'
            }, status=400)
        messages.error(request, 'You are not a member of this club.')
        return redirect('cambridge:students_clubs')

    # Only handle POST requests for leaving
    if request.method != 'POST':
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': False,
                'error': 'Invalid request method',
                'message': 'Only POST requests are allowed for leaving clubs.'
            }, status=405)
        messages.error(request, 'Invalid request method.')
        return redirect('cambridge:students_clubs')

    try:
        # Validate and sanitize input
        leave_reason = request.POST.get('leave_reason', '').strip()
        written_notice = request.POST.get('written_notice', '').strip()
        
        # Validate leave reason
        if not leave_reason:
            if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
                return JsonResponse({
                    'success': False,
                    'error': 'Validation error',
                    'message': 'Please provide a reason for leaving the club.'
                }, status=400)
            messages.error(request, 'Please provide a reason for leaving the club.')
            return redirect('cambridge:students_clubs')
        
        # Validate written notice
        if not written_notice:
            if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
                return JsonResponse({
                    'success': False,
                    'error': 'Validation error',
                    'message': 'Please provide a written notice to the club patron.'
                }, status=400)
            messages.error(request, 'Please provide a written notice to the club patron.')
            return redirect('cambridge:students_clubs')
        
        # Check minimum length for both fields
        if len(leave_reason) < 10 or len(written_notice) < 20:
            if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
                return JsonResponse({
                    'success': False,
                    'error': 'Validation error',
                    'message': 'Please provide more detailed reasons (leave reason: min 10 chars, written notice: min 20 chars).'
                }, status=400)
            messages.error(request, 'Please provide more detailed reasons (leave reason: min 10 chars, written notice: min 20 chars).')
            return redirect('cambridge:students_clubs')
        
        # Check maximum length
        if len(leave_reason) > 1000 or len(written_notice) > 2000:
            if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
                return JsonResponse({
                    'success': False,
                    'error': 'Validation error',
                    'message': 'Text is too long (leave reason: max 1000 chars, written notice: max 2000 chars).'
                }, status=400)
            messages.error(request, 'Text is too long (leave reason: max 1000 chars, written notice: max 2000 chars).')
            return redirect('cambridge:students_clubs')

        # Check for existing leave request - DISABLED in new club system
        # existing_leave_request = ClubLeaveRequest.objects.filter(
        #     student=student,
        #     club=club,
        #     status='pending'
        # ).first()
        
        # if existing_leave_request:
        #     if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
        #         return JsonResponse({
        #             'success': False,
        #             'error': 'Duplicate request',
        #             'message': f'You have already submitted a request to leave {club.name}.',
        #             'existing_request': {
        #                 'id': existing_leave_request.id,
        #                 'created_at': existing_leave_request.created_at.isoformat(),
        #                 'leave_reason': existing_leave_request.leave_reason
        #             }
        #         }, status=409)
        #     messages.warning(request, f'You have already submitted a request to leave {club.name}.')
        #     return redirect('cambridge:students_clubs')

        # Create new leave request - DISABLED in new club system
        # leave_request = ClubLeaveRequest.objects.create(
        #     student=student,
        #     club=club,
        #     leave_reason=leave_reason,
        #     written_notice=written_notice
        # )
        
        # For now, just deactivate the membership directly
        try:
            membership = ClubMembership.objects.get(student=student, club=club, is_active=True)
            membership.leave_club()
            leave_request = membership  # Use membership as the "request" for response
        except ClubMembership.DoesNotExist:
            if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
                return JsonResponse({
                    'success': False,
                    'error': 'Not a member',
                    'message': f'You are not a member of {club.name}.'
                }, status=400)
            messages.error(request, f'You are not a member of {club.name}.')
            return redirect('cambridge:students_clubs')
        
        # Success response
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': True,
                'message': f'Your request to leave {club.name} has been submitted. The club patron will review your written notice.',
                'leave_request': {
                    'id': leave_request.id,
                    'club_name': club.name,
                    'created_at': leave_request.created_at.isoformat(),
                    'leave_reason': leave_request.leave_reason,
                    'written_notice': leave_request.written_notice
                }
            })
        
        messages.success(request, f'Your request to leave {club.name} has been submitted. The club patron will review your written notice.')
        return redirect('cambridge:students_clubs')

    except Exception as e:
        # Log the error (in production, use proper logging)
        print(f"Error in leave_club view: {str(e)}")
        
        if request.headers.get('Accept') == 'application/json' or request.GET.get('format') == 'json':
            return JsonResponse({
                'success': False,
                'error': 'Server error',
                'message': 'An error occurred while processing your request. Please try again later.'
            }, status=500)
        
        messages.error(request, 'An error occurred while processing your request. Please try again later.')
        return redirect('cambridge:students_clubs')


def get_club_details(request, club_id):
    """
    API endpoint to get detailed information about a specific club.
    Includes student's join request status if authenticated.
    """
    try:
        # Get club details
        club = Club.objects.get(id=club_id)
        
        # Check if student is authenticated
        student = get_logged_in_student(request)
        has_pending_request = False
        existing_request = None
        
        if student:
            existing_request = ClubJoinRequest.objects.filter(
                student=student,
                club=club
            ).first()
            has_pending_request = existing_request is not None
        
        club_data = {
            'id': club.id,
            'name': club.name,
            'description': club.description,
            'logo_url': club.logo.url if club.logo else None,
            'has_pending_request': has_pending_request,
            'is_authenticated': student is not None
        }
        
        if existing_request:
            club_data['existing_request'] = {
                'id': existing_request.id,
                'created_at': existing_request.created_at.isoformat(),
                'interest_reason': existing_request.interest_reason
            }
        
        return JsonResponse({
            'success': True,
            'club': club_data
        })
        
    except Club.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Club not found',
            'message': 'The requested club does not exist.'
        }, status=404)
        
    except Exception as e:
        print(f"Error in get_club_details view: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': 'Server error',
            'message': 'An error occurred while fetching club details.'
        }, status=500)


def register_units(request):
    """Handle unit registration for students"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Invalid request method'})
    
    student = get_logged_in_student(request)
    if not student:
        return JsonResponse({'success': False, 'message': 'Not authenticated'})
    
    # Get the selected units data from the hidden input
    selected_units_data = request.POST.get('selected_units_data')
    semester = request.POST.get('semester', student.current_semester)
    
    if not selected_units_data:
        return JsonResponse({'success': False, 'message': 'No units data received'})
    
    try:
        # Parse the JSON data
        import json
        selected_units = json.loads(selected_units_data)
        
        if not selected_units:
            return JsonResponse({'success': False, 'message': 'Please select at least one unit to register'})
        
        # Validate that selected units are valid for the student's course
        unit_codes = [unit['code'] for unit in selected_units]
        course_units = CourseUnit.objects.filter(
            course=student.course,
            unit__unit_code__in=unit_codes
        ).select_related('unit')
        
        if len(course_units) != len(unit_codes):
            return JsonResponse({'success': False, 'message': 'Some selected units are not valid for your course'})
        
        # Import the RegisteredUnits model
        from .models import RegisteredUnits
        
        # Add units to the RegisteredUnits table
        registered_units = []
        for unit_data in selected_units:
            # Check if unit already registered for this semester
            existing_registration = RegisteredUnits.objects.filter(
                student=student,
                unit_code=unit_data['code'],
                semester=semester
            ).first()
            
            if not existing_registration:
                # Get the unit object
                unit = course_units.filter(unit__unit_code=unit_data['code']).first().unit
                
                # Create new registration record
                registration = RegisteredUnits.objects.create(
                    student=student,
                    unit_code=unit_data['code'],
                    semester=semester
                )
                
                registered_units.append({
                    'code': unit_data['code'],
                    'name': unit_data['name'],
                    'type': unit_data['type']
                })
            else:
                # Unit already registered for this semester
                registered_units.append({
                    'code': unit_data['code'],
                    'name': unit_data['name'],
                    'type': unit_data['type']
                })
        
        return JsonResponse({
            'success': True, 
            'message': f'Successfully registered for {len(registered_units)} units in Semester {semester}',
            'registered_units': registered_units,
            'semester': semester
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': 'Invalid units data format'})
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'Unit registration failed: {str(e)}'})