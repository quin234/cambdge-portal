from inspect import Signature
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.conf import settings
from .models import Course, Student, Unit, Result, Fee, HostelBooking, Teacher, TeacherUnitAssignment, CourseUnit, SystemSettings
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
            messages.error(request, 'Invalid Student ID or password. Please try again.')
    
    return render(request, 'cambridge/login.html')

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

    # Use stored fee_balance column directly (no calculations). Prefer Fee linked to student, then fallback to AdmNumber lookup
    fee_balance = 0
    try:
        fee_record = Fee.objects.filter(student=student).order_by('-updated_at').first()
        if not fee_record:
            fee_record = Fee.objects.filter(AdmNumber=student.studentID).order_by('-updated_at').first()
        if fee_record and getattr(fee_record, 'fee_balance', None) is not None:
            fee_balance = fee_record.fee_balance
    except Exception:
        fee_balance = 0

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
    
    # Get registered semesters for PDF download
    from .models import RegisteredUnits
    registered_semesters = RegisteredUnits.objects.filter(student=student).order_by('-semester').values_list('semester', flat=True).distinct()
    registered_semesters = list(registered_semesters)
    
    # For display keep cambridge_fee in sync with stored fee_balance (no calculations)
    cambridge_fee = fee_balance
    
    context = {
        'user_name': student.student_name,
        'student_id': student.studentID,
        'student_contact': student.student_contact,
        'course_name': student.course.course_name,
        'course_code': student.course.course_code,
        'county': student.county,
        'duration': student.duration,
        'study_session': student.study_session,
        'current_semester': student.current_semester,
        'semesters': semesters,
        'academic_years': academic_years,
        'selected_semester': selected_semester,
        'results': results,
        'all_results': all_results,
        'average_percentage': average_percentage,
        'overall_grade': overall_grade,
        'current_term': current_term,
        'fee_info': fee_info,
    'balance': fee_balance,
    'cambridge_fee': cambridge_fee,
        'hostel_booking': hostel_booking,
        'units_by_semester': filtered_units_by_semester,
        'current_semester_num': current_semester_num,
        'nominal_roll_enabled': system_settings.nominal_roll_signing_enabled,
        'can_register_next_semester': can_register,
        'has_registered_next_semester': student.has_registered_next_semester,
        'max_semester_limit': system_settings.max_semester_limit,
    }
    return render(request, 'cambridge/dashboard.html', context)

def student_results_print(request):
    """View for printing student results with letterhead"""
    student = get_logged_in_student(request)
    if not student:
        return redirect('cambridge:login')

    # Get selected semester from request or use most recent
    selected_semester = request.GET.get('semester')
    
    # Get all unique semesters for this student
    semesters = Result.objects.filter(studentID=student).order_by('-semester').values_list('semester', flat=True).distinct()
    semesters = list(semesters)
    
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

    context = {
        'student': student,
        'results': results,
        'selected_semester': selected_semester,
        'average_percentage': average_percentage,
        'overall_grade': overall_grade,
    }
    return render(request, 'cambridge/student_results_print.html', context)

def student_registered_units_print(request):
    """View for printing student registered units with letterhead"""
    student = get_logged_in_student(request)
    if not student:
        return redirect('cambridge:login')

    # Get selected semester from request or use current semester
    selected_semester = request.GET.get('semester', student.current_semester)
    
    # Get all unique semesters where student has registered units
    from .models import RegisteredUnits
    semesters = RegisteredUnits.objects.filter(student=student).order_by('-semester').values_list('semester', flat=True).distinct()
    semesters = list(semesters)
    
    if not selected_semester and semesters:
        selected_semester = semesters[0]  # Most recent by default

    # Get registered units for the selected semester
    registered_units = RegisteredUnits.objects.filter(student=student, semester=selected_semester) if selected_semester else []

    # Get course units for comparison to show unit types
    course_units = CourseUnit.objects.filter(course=student.course).select_related('unit')
    unit_types = {cu.unit.unit_code: cu.is_core for cu in course_units}

    # Add unit type information to registered units
    for unit in registered_units:
        unit.is_core = unit_types.get(unit.unit_code, True)

    # Calculate summary statistics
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

def download_registered_units_pdf(request):
    """View for downloading student registered units as PDF"""
    try:
        from io import BytesIO
        from reportlab.lib.pagesizes import letter, A4
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.lib import colors
        from reportlab.pdfgen import canvas
        from django.http import HttpResponse
        import os
    except ImportError:
        # Fallback if reportlab is not installed
        from django.http import HttpResponse
        return HttpResponse("PDF generation requires reportlab library. Please install it using: pip install reportlab", 
                          content_type='text/plain', status=500)
    
    student = get_logged_in_student(request)
    if not student:
        return redirect('cambridge:login')

    # Get selected semester from request or use current semester
    selected_semester = request.GET.get('semester', student.current_semester)
    
    # Get all unique semesters where student has registered units
    from .models import RegisteredUnits
    semesters = RegisteredUnits.objects.filter(student=student).order_by('-semester').values_list('semester', flat=True).distinct()
    semesters = list(semesters)
    
    if not selected_semester and semesters:
        selected_semester = semesters[0]  # Most recent by default

    # Get registered units for the selected semester
    registered_units = RegisteredUnits.objects.filter(student=student, semester=selected_semester) if selected_semester else []

    # Get course units for comparison to show unit types
    course_units = CourseUnit.objects.filter(course=student.course).select_related('unit')
    unit_types = {cu.unit.unit_code: cu.is_core for cu in course_units}

    # Add unit type information to registered units
    for unit in registered_units:
        unit.is_core = unit_types.get(unit.unit_code, True)

    # Calculate summary statistics
    total_units = len(registered_units)
    core_units = len([u for u in registered_units if getattr(u, 'is_core', True)])
    elective_units = total_units - core_units

    # Create the PDF
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    elements = []
    
    # Get styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=30,
        alignment=1,  # Center alignment
        textColor=colors.darkblue
    )
    
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Heading2'],
        fontSize=12,
        spaceAfter=20,
        alignment=1,  # Center alignment
        textColor=colors.darkblue
    )
    
    normal_style = styles['Normal']
    
    # Add title
    title = Paragraph("CAMBRIDGE COLLEGE", title_style)
    elements.append(title)
    
    # Add subtitle
    subtitle = Paragraph("REGISTERED UNITS REPORT", subtitle_style)
    elements.append(subtitle)
    #Add header file
     
    # headerfile = Image("LetterHeadResult.png",4*inch,3*inch)
    # elements.append(headerfile)
    # Add student information
    student_info = [
        ["Student Name:", student.student_name],
        ["Student ID:", student.studentID],
        ["Course:", f"{student.course.course_code} - {student.course.course_name}"],
        ["Semester:", f"Semester {selected_semester}"],
        ["Report Date:", timezone.now().strftime("%B %d, %Y")]
    ]
    
    student_table = Table(student_info, colWidths=[2*inch, 4*inch])
    student_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(student_table)
    elements.append(Spacer(1, 20))
    
    # Add summary statistics
    summary_data = [
        ["Total Units Registered:", str(total_units)],
        ["Core Units:", str(core_units)],
        ["Elective Units:", str(elective_units)]
    ]
    
    # summary_table = Table(summary_data, colWidths=[2*inch, 1*inch])
    # summary_table.setStyle(TableStyle([
    #     ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    #     ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    #     ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
    #     ('FONTSIZE', (0, 0), (-1, -1), 10),
    #     ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    #     ('TOPPADDING', (0, 0), (-1, -1), 6),
    #     ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
    # ]))
    # elements.append(summary_table)
    # elements.append(Spacer(1, 20))
    
    # Add registered units table
    if registered_units:
        # Table header
        table_data = [['Unit Code', 'Unit Name', ' Signature']]
        
        # Add unit data
        for unit in registered_units:
            unit_type = "Core" if getattr(unit, 'is_core', True) else "Elective"
            registration_date = unit.registration_date.strftime("%B %d, %Y")
            table_data.append([
                unit.unit_code,
                unit.unit.unit_name
                
            ])
        
        # Create table
        units_table = Table(table_data, colWidths=[1.2*inch, 3*inch, 1*inch, 1.5*inch])
        units_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),  # Header row
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),      # Data rows
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))
        elements.append(units_table)
    else:
        # No units registered message
        no_units_msg = Paragraph("No units registered for this semester.", normal_style)
        elements.append(no_units_msg)
    
    # Build PDF
    doc.build(elements)
    buffer.seek(0)
    
    # Create HTTP response
    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="registered_units_semester_{selected_semester}_{student.studentID}.pdf"'
    
    return response

def courses(request):
    student = get_logged_in_student(request)
    if not student:
        return redirect('cambridge:login')
    course_list = Course.objects.all()
    context = {
        'courses': course_list,
        'user_name': student.student_name,
        'student_id': student.studentID,
    }
    return render(request, 'cambridge/courses.html', context)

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
        return JsonResponse({'success': False, 'message': 'Nominal roll signing is currently disabled'})
    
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