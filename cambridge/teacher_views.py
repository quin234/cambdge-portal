from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.db import models
from django.conf import settings
from .models import Teacher, TeacherUnitAssignment, Unit, Student, Result, Course, TeacherAttendance, RegisteredUnits
import json

def get_logged_in_teacher(request):
    """Helper function to get the logged-in teacher from session"""
    teacher_id = request.session.get('teacher_id')
    if teacher_id:
        try:
            return Teacher.objects.get(id=teacher_id, is_active=True)
        except Teacher.DoesNotExist:
            return None
    return None

def teacher_login(request):
    """Teacher login view"""
    if request.method == 'POST':
        teacher_id = request.POST.get('teacher_id')
        password = request.POST.get('password')
        
        # Authenticate teacher
        teacher = authenticate(request, teacher_id=teacher_id, password=password)
        
        if teacher is not None:
            # Store teacher ID in session
            request.session['teacher_id'] = teacher.id
            messages.success(request, f'Welcome back, {teacher.teacher_name}!')
            return redirect('cambridge:teacher_dashboard')
        else:
            messages.error(request, 'Invalid Teacher ID or password. Please try again.')
    
    return render(request, 'cambridge/teacher_login.html')

def teacher_logout(request):
    """Teacher logout view"""
    if 'teacher_id' in request.session:
        del request.session['teacher_id']
    messages.success(request, 'You have been successfully logged out.')
    return redirect('cambridge:teacher_login')

def teacher_dashboard(request):
    """Teacher dashboard view"""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return redirect('cambridge:teacher_login')
    
    # Get current semester
    current_semester = "2"  # You can make this dynamic
    
    # Get teacher's assigned units for current semester
    assigned_units = teacher.get_active_assignments(semester=current_semester)
    
    # If no assignments found for current semester, show all active assignments
    if not assigned_units.exists():
        assigned_units = teacher.get_active_assignments()
    
    # Get system settings
    from .models import SystemSettings
    system_settings = SystemSettings.get_settings()
    
    context = {
        'teacher': teacher,
        'assigned_units': assigned_units,
        'current_semester': current_semester,
        'system_settings': system_settings,
    }
    return render(request, 'cambridge/teacher_dashboard.html', context)

def teacher_unit_students(request, unit_code):
    """View to display students for a specific unit"""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return redirect('cambridge:teacher_login')
    
    # Verify teacher is assigned to this unit
    unit_assignment = get_object_or_404(
        TeacherUnitAssignment,
        teacher=teacher,
        unit__unit_code=unit_code,
        is_active=True
    )
    
    unit = unit_assignment.unit
    semester = unit_assignment.semester

    # Get teacher's assigned units for current semester
    # This will be used to populate the subject dropdown
    assigned_units = teacher.get_active_assignments()

    context = {
        'teacher': teacher,
        'unit': unit,
        'semester': semester,
        'assigned_units': assigned_units,
    }
    
    return render(request, 'cambridge/teacher_unit_students.html', context)

@csrf_exempt
def save_student_results(request):
    """API endpoint to save student results"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Invalid request method'})
    
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Not authenticated'})
    
    try:
        data = json.loads(request.body)
        unit_code = data.get('unit_code')
        semester = data.get('semester')
        # Convert semester to int if possible (for 1, 2, 3), else keep as string (e.g. 'Summer')
        if isinstance(semester, str) and semester.isdigit():
            semester = int(semester)
        results_data = data.get('results', [])
        
        # Validate required fields
        if not unit_code or not semester:
            return JsonResponse({'success': False, 'message': 'Unit code and semester are required'})
        
        # Verify teacher is assigned to this unit (check without semester first, then with semester)
        try:
            unit_assignment = TeacherUnitAssignment.objects.get(
                teacher=teacher,
                unit__unit_code=unit_code,
                semester=semester,
                is_active=True
            )
        except TeacherUnitAssignment.DoesNotExist:
            # Try to find assignment without semester constraint
            try:
                unit_assignment = TeacherUnitAssignment.objects.get(
                    teacher=teacher,
                    unit__unit_code=unit_code,
                    is_active=True
                )
                # If found, update the semester for this assignment
                unit_assignment.semester = semester
                unit_assignment.save()
            except TeacherUnitAssignment.DoesNotExist:
                return JsonResponse({'success': False, 'message': 'You are not authorized to enter results for this unit'})
        
        unit = unit_assignment.unit
        saved_count = 0
        updated_count = 0
        
        for result_data in results_data:
            student_id = result_data.get('student_id')
            total_marks = result_data.get('total_marks')
            grade = result_data.get('grade')
            if not all([student_id, total_marks is not None, grade]):
                continue
            # Validate marks (0-100)
            try:
                total_marks = int(total_marks)
            except Exception:
                continue
            if not (0 <= total_marks <= 100):
                continue
            try:
                student = Student.objects.get(studentID=student_id)
                # Verify that the student is enrolled in a course that includes this unit
                if not student.course.courseunit_set.filter(unit=unit).exists():
                    continue  # Skip students not enrolled in this unit
                # Check if result already exists
                result, created = Result.objects.get_or_create(
                    studentID=student,
                    unit=unit,
                    semester=semester,
                    defaults={
                        'total_marks': total_marks,
                        'grade': grade
                    }
                )
                if not created:
                    # Update existing result
                    result.total_marks = total_marks
                    result.grade = grade
                    result.save()
                    updated_count += 1
                else:
                    saved_count += 1
            except Student.DoesNotExist:
                continue
        
        return JsonResponse({
            'success': True,
            'message': f'Results saved successfully. {saved_count} new results, {updated_count} updated.',
            'saved_count': saved_count,
            'updated_count': updated_count
        })
        
    except TeacherUnitAssignment.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'You are not authorized to enter results for this unit'})
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'Error saving results: {str(e)}'})

def teacher_unit_students_filter(request):
    """AJAX endpoint to filter and display student results for a specific unit and semester."""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)

    semester = request.GET.get('semester')
    unit_code = request.GET.get('subject') # 'subject' parameter from frontend

    if not semester or not unit_code:
        return JsonResponse({'success': False, 'message': 'Semester and Subject are required'}, status=400)

    try:
        # Verify teacher is assigned to this unit for the selected semester
        unit_assignment = TeacherUnitAssignment.objects.get(
            teacher=teacher,
            unit__unit_code=unit_code,
            semester=semester,
            is_active=True
        )
        unit = unit_assignment.unit
    except TeacherUnitAssignment.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'You are not assigned to this unit for the selected semester.'}, status=403)

    # Get students who are enrolled in courses that include this unit
    students = Student.objects.filter(
        course__courseunit__unit=unit
    ).distinct().order_by('student_name')

    # Get existing results for this unit and semester
    existing_results = Result.objects.filter(
        unit=unit,
        semester=semester
    ).values('studentID__studentID', 'total_marks', 'grade')

    results_map = {res['studentID__studentID']: {'total_marks': res['total_marks'], 'grade': res['grade']} for res in existing_results}

    context = {
        'unit': unit,
        'semester': semester,
        'students': students,
        'results_map': results_map, # Pass the map for easy lookup
    }
    return render(request, 'cambridge/teacher_unit_students_results_table.html', context)


def load_teacher_results(request):
    """Load teacher results for selected subject and semester"""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Teacher not authenticated'})
    
    # Get parameters
    subject = request.GET.get('subject')
    semester = request.GET.get('semester')
    
    if not subject or not semester:
        return JsonResponse({'success': False, 'message': 'Subject and semester are required'})
    
    try:
        # Verify teacher is assigned to this unit
        unit_assignment = TeacherUnitAssignment.objects.filter(
            teacher=teacher,
            unit__unit_code=subject,
            is_active=True
        ).first()
        
        if not unit_assignment:
            return JsonResponse({'success': False, 'message': 'You are not assigned to this unit'})
        
        # Get results for the selected subject and semester
        results = Result.objects.filter(
            unit__unit_code=subject,
            semester=str(semester)
        ).select_related('studentID')
        
        # Format results for JSON response
        results_data = []
        for result in results:
            results_data.append({
                'student_name': result.studentID.student_name,
                'course_code': result.unit.unit_code,
                'marks': result.total_marks,
                'grade': result.grade
            })
        
        return JsonResponse({
            'success': True,
            'results': results_data,
            'count': len(results_data)
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False, 
            'message': f'Error loading results: {str(e)}'
        })

def load_students_for_marks(request):
    """Load students for marks entry based on enrollment semester and subject"""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Teacher not authenticated'})
    
    # Get parameters
    enrollment_semester = request.GET.get('enrollment_semester')
    marks_semester = request.GET.get('marks_semester')
    subject = request.GET.get('subject')
    
    if not enrollment_semester or not marks_semester or not subject:
        return JsonResponse({'success': False, 'message': 'All parameters are required'})
    
    try:
        # Verify teacher is assigned to this unit
        unit_assignment = TeacherUnitAssignment.objects.filter(
            teacher=teacher,
            unit__unit_code=subject,
            is_active=True
        ).first()
        
        if not unit_assignment:
            return JsonResponse({'success': False, 'message': 'You are not assigned to this unit'})
        
        # Get students enrolled in courses that include this unit
        # This represents students who are enrolled in the unit
        students = Student.objects.filter(
            course__courseunit__unit__unit_code=subject
        ).distinct()
        
        # Format students for JSON response
        students_data = []
        for student in students:
            students_data.append({
                'id': student.id,
                'student_name': student.student_name,
                'admission_number': student.studentID
            })
        
        return JsonResponse({
            'success': True,
            'students': students_data
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False, 
            'message': f'Error loading students: {str(e)}'
        })


    """Debug view to check database state"""
    try:
        # Check if there are any results in the database
        total_results = Result.objects.count()
        print(f"DEBUG: Total results in database: {total_results}")
        
        # Check if there are any students
        total_students = Student.objects.count()
        print(f"DEBUG: Total students in database: {total_students}")
        
        # Check if there are any teachers
        total_teachers = Teacher.objects.count()
        print(f"DEBUG: Total teachers in database: {total_teachers}")
        
        # Check if there are any units
        total_units = Unit.objects.count()
        print(f"DEBUG: Total units in database: {total_units}")
        
        # Check if there are any teacher assignments
        total_assignments = TeacherUnitAssignment.objects.count()
        print(f"DEBUG: Total teacher assignments in database: {total_assignments}")
        
        # Show some sample data
        sample_results = Result.objects.all()[:5]
        sample_data = []
        for result in sample_results:
            sample_data.append({
                'student_name': result.student.student_name,
                'subject': result.subject,
                'semester': result.semester,
                'marks': result.total_marks,
                'grade': result.grade
            })
        
        return JsonResponse({
            'success': True,
            'debug_info': {
                'total_results': total_results,
                'total_students': total_students,
                'total_teachers': total_teachers,
                'total_units': total_units,
                'total_assignments': total_assignments,
                'sample_results': sample_data
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })



@csrf_exempt
def save_student_marks(request):
    """Save student marks for the selected semester"""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Teacher not authenticated'})
    
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Only POST method allowed'})
    
    try:
        data = json.loads(request.body)
        enrollment_semester = data.get('enrollment_semester')
        marks_semester = data.get('marks_semester')
        subject = data.get('subject')
        results = data.get('results', [])
        
        if not all([enrollment_semester, marks_semester, subject, results]):
            return JsonResponse({'success': False, 'message': 'Missing required parameters'})
        
        # Verify teacher is assigned to this unit
        unit_assignment = TeacherUnitAssignment.objects.filter(
            teacher=teacher,
            unit__unit_code=subject,
            is_active=True
        ).first()
        
        if not unit_assignment:
            return JsonResponse({'success': False, 'message': 'You are not assigned to this unit'})
        
        # Save results
        saved_count = 0
        for result_data in results:
            student_id = result_data.get('student_id')
            total_marks = result_data.get('total_marks')
            grade = result_data.get('grade')
            
            if student_id and total_marks:
                # Get the student object
                try:
                    student = Student.objects.get(id=student_id)
                    # Get the Unit instance
                    unit = Unit.objects.get(unit_code=subject)
                    # Create or update result
                    result, created = Result.objects.update_or_create(
                        studentID=student,
                        unit=unit,
                        semester=str(marks_semester),
                        defaults={
                            'total_marks': total_marks,
                            'grade': grade
                        }
                    )
                    saved_count += 1
                except Student.DoesNotExist:
                    continue
                except Unit.DoesNotExist:
                    continue
        
        return JsonResponse({
            'success': True,
            'message': f'Successfully saved {saved_count} results',
            'saved_count': saved_count
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error saving marks: {str(e)}'
        })

def search_available_units(request):
    """Search available units for teacher self-assignment"""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Teacher not authenticated'})
    
    # Check if self-assignment is enabled
    from .models import SystemSettings
    system_settings = SystemSettings.get_settings()
    if not system_settings.teacher_self_assignment_enabled:
        return JsonResponse({'success': False, 'message': 'Self-assignment is not enabled'})
    
    search_term = request.GET.get('search', '').strip()
    if not search_term:
        return JsonResponse({'success': False, 'message': 'Search term is required'})
    
    try:
        # Search units by name or code
        from .models import Unit, TeacherUnitAssignment
        units = Unit.objects.filter(
            models.Q(unit_name__icontains=search_term) | 
            models.Q(unit_code__icontains=search_term)
        )
        
        # Get units that are already assigned to any teacher (including current teacher)
        assigned_units = TeacherUnitAssignment.objects.filter(
            is_active=True
        ).values_list('unit__unit_code', flat=True)
        
        # Get current teacher's assigned units
        teacher_assigned_units = TeacherUnitAssignment.objects.filter(
            teacher=teacher,
            is_active=True
        ).values_list('unit__unit_code', flat=True)
        
        # Format units for response - only show units that are NOT assigned to anyone
        units_data = []
        for unit in units:
            is_assigned_to_anyone = unit.unit_code in assigned_units
            is_assigned_to_me = unit.unit_code in teacher_assigned_units
            
            # Only include units that are not assigned to anyone
            if not is_assigned_to_anyone:
                units_data.append({
                    'unit_code': unit.unit_code,
                    'unit_name': unit.unit_name,
                    'is_assigned': False,
                    'is_assigned_to_me': False
                })
        
        return JsonResponse({
            'success': True,
            'units': units_data
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error searching units: {str(e)}'
        })

@csrf_exempt
def assign_unit_to_teacher(request):
    """Assign a unit to the logged-in teacher"""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Teacher not authenticated'})
    
    # Check if self-assignment is enabled
    from .models import SystemSettings
    system_settings = SystemSettings.get_settings()
    if not system_settings.teacher_self_assignment_enabled:
        return JsonResponse({'success': False, 'message': 'Self-assignment is not enabled'})
    
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Only POST method allowed'})
    
    try:
        data = json.loads(request.body)
        unit_code = data.get('unit_code')
        
        if not unit_code:
            return JsonResponse({'success': False, 'message': 'Unit code is required'})
        
        # Check if unit exists
        from .models import Unit, TeacherUnitAssignment
        try:
            unit = Unit.objects.get(unit_code=unit_code)
        except Unit.DoesNotExist:
            return JsonResponse({'success': False, 'message': f'Unit {unit_code} not found'})
        
        # Check if unit is already assigned to any teacher
        existing_assignment = TeacherUnitAssignment.objects.filter(
            unit=unit,
            is_active=True
        ).first()
        
        if existing_assignment:
            if existing_assignment.teacher == teacher:
                return JsonResponse({
                    'success': False, 
                    'message': f'Unit {unit_code} is already assigned to you'
                })
            else:
                return JsonResponse({
                    'success': False, 
                    'message': f'Unit {unit_code} is already assigned to another teacher'
                })
        
        # Check if teacher already has too many assignments (optional limit)
        teacher_assignments_count = TeacherUnitAssignment.objects.filter(
            teacher=teacher,
            is_active=True
        ).count()
        
        # Optional: Add a limit on how many units a teacher can assign to themselves
        # if teacher_assignments_count >= 5:  # Example limit
        #     return JsonResponse({
        #         'success': False,
        #         'message': 'You have reached the maximum number of unit assignments'
        #     })
        
        # Create assignment for current semester (default to semester 1)
        assignment = TeacherUnitAssignment.objects.create(
            teacher=teacher,
            unit=unit,
            semester="1",  # Default semester
            is_active=True
        )
        
        return JsonResponse({
            'success': True,
            'message': f'Successfully assigned unit "{unit.unit_name}" ({unit_code}) to yourself'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error assigning unit: {str(e)}'
        })

def calculate_grade(marks):
    """Calculate grade based on marks"""
    if marks >= 80:
        return "A"
    elif marks >= 70:
        return "B"
    elif marks >= 60:
        return "C"
    elif marks >= 50:
        return "D"
    else:
        return "F"

@csrf_exempt
def teacher_sign_in(request):
    """Handle teacher sign-in"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Only POST method allowed'})
    
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Teacher not authenticated'})
    
    try:
        # Get exact current timestamp when button is clicked
        now = timezone.now()
        local_time = now + timezone.timedelta(hours=0)
        current_date = local_time.date()
        
        # Check if teacher already has ANY attendance record for today (prevent multiple sign-ins per day)
        print(f"DEBUG: Checking attendance for teacher {teacher.teacher_name} on {current_date}")
        
        try:
            attendance = TeacherAttendance.objects.get(
                teacher=teacher,
                attendance_date=current_date
            )
            print(f"DEBUG: Found existing attendance record")
            
            # Check if teacher is currently signed in
            if not attendance.logout_time:
                # Teacher is currently signed in
                local_time_in = attendance.login_time + timezone.timedelta(hours=3)
                return JsonResponse({
                    'success': False, 
                    'message': 'You are already signed in for today',
                    'status': 'signed_in',
                    'time_in': local_time_in.strftime('%I:%M %p')
                })
            else:
                # Teacher was already signed in and signed out today - prevent multiple sign-ins
                local_time_in = attendance.login_time + timezone.timedelta(hours=3)
                local_time_out = attendance.logout_time + timezone.timedelta(hours=3)
                return JsonResponse({
                    'success': False, 
                    'message': f'You have already signed in today from {local_time_in.strftime("%I:%M %p")} to {local_time_out.strftime("%I:%M %p")}. Only one sign-in per day is allowed.',
                    'status': 'already_signed_in_today',
                    'time_in': local_time_in.strftime('%I:%M %p'),
                    'time_out': local_time_out.strftime('%I:%M %p')
                })
        except TeacherAttendance.DoesNotExist:
            # No attendance record for today - create NEW record
            print(f"DEBUG: No existing record found, creating new attendance record")
            attendance = TeacherAttendance.objects.create(
                teacher=teacher,
                login_time=local_time
            )
            print(f"DEBUG: Created new attendance record with ID: {attendance.id}")
        
        return JsonResponse({
            'success': True,
            'message': f'Successfully signed in at {local_time.strftime("%I:%M %p")}',
            'status': 'signed_in',
            'time_in': local_time.strftime('%I:%M %p'),
            'sign_in_disabled': True,  # Disable Sign In button for the rest of the day
            'sign_out_enabled': True   # Enable Sign Out button
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error signing in: {str(e)}'
        })

@csrf_exempt
def teacher_sign_out(request):
    """Handle teacher sign-out with 1-hour minimum requirement"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Only POST method allowed'})
    
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Teacher not authenticated'})
    
    try:
        # Get current time in local timezone (add 3 hours for EAT)
        current_time = timezone.now()
        local_time = current_time + timezone.timedelta(hours=3)
        current_date = local_time.date()
        
        # Get today's attendance record
        print(f"DEBUG: Looking for attendance record for teacher {teacher.teacher_name} on {current_date}")
        
        try:
            attendance = TeacherAttendance.objects.get(
                teacher=teacher,
                attendance_date=current_date
            )
            print(f"DEBUG: Found attendance record for sign-out, ID: {attendance.id}")
        except TeacherAttendance.DoesNotExist:
            print(f"DEBUG: No attendance record found for sign-out")
            return JsonResponse({
                'success': False,
                'message': 'You are not signed in for today'
            })
        
        # Check if already signed out
        if attendance.logout_time:
            return JsonResponse({
                'success': False,
                'message': 'You are already signed out for today',
                'status': 'signed_out'
            })
        
        # Calculate time difference since sign-in
        time_diff = timezone.now() - attendance.login_time
        hours_diff = time_diff.total_seconds() / 3600
        
                # Check if 1 hour has passed
        if hours_diff < 0.10:
            # Calculate when they can sign out (1700 PM format)
            sign_out_time = attendance.login_time + timezone.timedelta(hours=1)
            local_sign_out_time = sign_out_time + timezone.timedelta(hours=3)
            sign_out_time_str = local_sign_out_time.strftime('%I:%M %p')
            
            return JsonResponse({
                'success': False,
                'message': 'You can sign out at 1700 PM',
                'status': 'signed_in',
                'can_sign_out_at': sign_out_time_str,
                'hours_remaining': round(1.0 - hours_diff, 2),
                'time_restriction': True
            })
        
        # Sign out (1 hour or more has passed) - update existing record with sign-out time
        attendance.logout_time = local_time
        attendance.save()
        
        return JsonResponse({
            'success': True,
            'message': f'Successfully signed out at {local_time.strftime("%I:%M %p")}',
            'status': 'signed_out',
            'time_out': local_time.strftime('%I:%M %p'),
            'sign_out_disabled': True,  # Disable Sign Out button after signing out
            'sign_in_disabled': True    # Keep Sign In button disabled until next day
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error signing out: {str(e)}'
        })

def get_teacher_weekly_attendance(request):
    """Get teacher's attendance records for the current week (Monday to today)"""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Teacher not authenticated'})
    
    try:
        # Get current date in local timezone
        current_time = timezone.now()
        local_time = current_time + timezone.timedelta(hours=3)
        current_date = local_time.date()
        
        # Calculate Monday of current week
        # weekday() returns 0 for Monday, 6 for Sunday
        days_since_monday = current_date.weekday()
        monday_date = current_date - timezone.timedelta(days=days_since_monday)
        
        # Get attendance records from Monday to today
        attendance_records = TeacherAttendance.objects.filter(
            teacher=teacher,
            attendance_date__gte=monday_date,
            attendance_date__lte=current_date
        ).order_by('attendance_date')
        
        # Create a list of all weekdays from Monday to today
        weekdays = []
        current_weekday = monday_date
        while current_weekday <= current_date:
            weekdays.append(current_weekday)
            current_weekday += timezone.timedelta(days=1)
        
        # Format attendance data
        attendance_data = []
        for weekday in weekdays:
            # Find attendance record for this day
            attendance_record = attendance_records.filter(attendance_date=weekday).first()
            
            # Get day name
            day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            day_name = day_names[weekday.weekday()]
            
            if attendance_record:
                # Use the raw time as stored in the database (no timezone conversion)
                sign_in_time = attendance_record.login_time.strftime('%I:%M %p')
                if attendance_record.logout_time:
                    sign_out_time = attendance_record.logout_time.strftime('%I:%M %p')
                else:
                    # Check if this is from a previous day (teacher never signed out)
                    if attendance_record.attendance_date < current_date:
                        sign_out_time = "Never left School"
                    else:
                        sign_out_time = "Not signed out"
            else:
                sign_in_time = "No record"
                sign_out_time = "No record"
            
            attendance_data.append({
                'day_name': day_name,
                'date': weekday.strftime('%Y-%m-%d'),
                'sign_in_time': sign_in_time,
                'sign_out_time': sign_out_time,
                'has_record': attendance_record is not None
            })
        
        return JsonResponse({
            'success': True,
            'attendance_data': attendance_data,
            'week_start': monday_date.strftime('%Y-%m-%d'),
            'week_end': current_date.strftime('%Y-%m-%d')
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error getting weekly attendance: {str(e)}'
        })

def get_teacher_attendance_status(request):
    """Get current teacher attendance status"""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Teacher not authenticated'})
    
    try:
        # Get current time in local timezone (add 3 hours for EAT)
        current_time = timezone.now()
        local_time = current_time + timezone.timedelta(hours=3)
        current_date = local_time.date()
        
        # Get today's attendance record
        try:
            attendance = TeacherAttendance.objects.get(
                teacher=teacher,
                attendance_date=current_date
            )
            
            if attendance.logout_time:
                # Teacher is signed out for today
                # Convert stored times to local timezone for display (add 3 hours)
                local_time_in = attendance.login_time + timezone.timedelta(hours=3)
                local_time_out = attendance.logout_time + timezone.timedelta(hours=3)
                
                return JsonResponse({
                    'success': True,
                    'status': 'signed_out',
                    'message': 'You are currently signed out.',
                    'time_in': local_time_in.strftime('%I:%M %p'),
                    'time_out': local_time_out.strftime('%I:%M %p'),
                    'sign_in_disabled': True,  # Keep Sign In disabled until next day
                    'sign_out_disabled': True   # Keep Sign Out disabled
                })
            else:
                # Teacher is signed in - check if they can sign out
                now = timezone.now()
                time_diff = now - attendance.login_time
                hours_diff = time_diff.total_seconds() / 3600
                
                # Convert stored time to local timezone for display (add 3 hours)
                local_time_in = attendance.login_time + timezone.timedelta(hours=3)
                
                if hours_diff < 1.0:
                    # Cannot sign out yet
                    sign_out_time = attendance.login_time + timezone.timedelta(hours=1)
                    local_sign_out_time = sign_out_time + timezone.timedelta(hours=3)
                    sign_out_time_str = local_sign_out_time.strftime('%I:%M %p')
                    hours_remaining = round(1.0 - hours_diff, 2)
                    
                    return JsonResponse({
                        'success': True,
                        'status': 'signed_in',
                        'message': f'You are signed in since {local_time_in.strftime("%I:%M %p")}. You can sign out at {sign_out_time_str}',
                        'time_in': local_time_in.strftime('%I:%M %p'),
                        'can_sign_out_at': sign_out_time_str,
                        'hours_remaining': hours_remaining,
                        'sign_in_disabled': True,  # Sign In button disabled for the day
                        'sign_out_enabled': True,   # Sign Out button enabled but with time restriction
                        'time_restriction': True
                    })
                else:
                    # Can sign out
                    return JsonResponse({
                        'success': True,
                        'status': 'signed_in',
                        'message': f'You are signed in since {local_time_in.strftime("%I:%M %p")}. You can sign out now.',
                        'time_in': local_time_in.strftime('%I:%M %p'),
                        'can_sign_out': True,
                        'sign_in_disabled': True,  # Sign In button disabled for the day
                        'sign_out_enabled': True   # Sign Out button enabled
                    })
                
        except TeacherAttendance.DoesNotExist:
            # No attendance record for today - teacher can sign in
            return JsonResponse({
                'success': True,
                'status': 'signed_out',
                'message': 'You are currently signed out.',
                'sign_in_enabled': True,   # Sign In button enabled
                'sign_out_disabled': True  # Sign Out button disabled
            })
            
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error getting attendance status: {str(e)}'
        }) 

def registered_student_results_entry(request):
    """View for teachers to enter results for students who have registered for their assigned units"""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return redirect('cambridge:teacher_login')
    
    # Get teacher's assigned units
    assigned_units = teacher.get_active_assignments()
    
    context = {
        'teacher': teacher,
        'assigned_units': assigned_units,
    }
    
    return render(request, 'cambridge/registered_student_results_entry.html', context)

def get_registered_students_for_unit(request):
    """API endpoint to get students who have registered for a specific unit"""
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
    
    if request.method != 'GET':
        return JsonResponse({'success': False, 'message': 'Invalid request method'}, status=405)
    
    unit_code = request.GET.get('unit_code')
    semester = request.GET.get('semester')
    
    if not unit_code or not semester:
        return JsonResponse({'success': False, 'message': 'Unit code and semester are required'}, status=400)
    
    try:
        # Verify teacher is assigned to this unit
        unit_assignment = TeacherUnitAssignment.objects.get(
            teacher=teacher,
            unit__unit_code=unit_code,
            is_active=True
        )
        unit = unit_assignment.unit
    except TeacherUnitAssignment.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'You are not assigned to this unit'}, status=403)
    
    try:
        # Convert semester to integer for the query
        semester_int = int(semester)
        
        # Get students who have registered for this unit in the specified semester
        registered_students = RegisteredUnits.objects.filter(
            unit_code=unit_code,
            semester=semester_int
        ).select_related('student', 'student__course')
        
        # Get existing results for this unit and semester
        existing_results = Result.objects.filter(
            unit=unit,
            semester=semester
        ).values('studentID__id', 'total_marks', 'grade')
        
        results_map = {res['studentID__id']: {'total_marks': res['total_marks'], 'grade': res['grade']} for res in existing_results}
        
        students_data = []
        for registration in registered_students:
            student = registration.student
            existing_result = results_map.get(student.id)
            
            students_data.append({
                'student_id': student.id,
                'student_name': student.student_name,
                'student_id_number': student.studentID,
                'course_code': student.course.course_code,
                'course_name': student.course.course_name,
                'existing_marks': existing_result['total_marks'] if existing_result else None,
                'existing_grade': existing_result['grade'] if existing_result else None,
                'has_result': existing_result is not None
            })
        
        return JsonResponse({
            'success': True,
            'unit_code': unit_code,
            'unit_name': unit.unit_name,
            'semester': semester,
            'students': students_data,
            'total_students': len(students_data)
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'Error loading students: {str(e)}'}, status=500)

@csrf_exempt
def save_registered_student_results(request):
    """API endpoint to save results for registered students"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Invalid request method'}, status=405)
    
    teacher = get_logged_in_teacher(request)
    if not teacher:
        return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
    
    try:
        data = json.loads(request.body)
        unit_code = data.get('unit_code')
        semester = data.get('semester')
        results_data = data.get('results', [])
        
        if not unit_code or not semester:
            return JsonResponse({'success': False, 'message': 'Unit code and semester are required'}, status=400)
        
        # Verify teacher is assigned to this unit
        try:
            unit_assignment = TeacherUnitAssignment.objects.get(
                teacher=teacher,
                unit__unit_code=unit_code,
                is_active=True
            )
            unit = unit_assignment.unit
        except TeacherUnitAssignment.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'You are not authorized to enter results for this unit'}, status=403)
        
        saved_count = 0
        updated_count = 0
        errors = []
        
        for result_data in results_data:
            student_id = result_data.get('student_id')
            total_marks = result_data.get('total_marks')
            grade = result_data.get('grade')
            
            if not all([student_id, total_marks is not None, grade]):
                errors.append(f"Missing data for student {student_id}")
                continue
            
            # Validate marks (0-100)
            try:
                total_marks = int(total_marks)
                if not (0 <= total_marks <= 100):
                    errors.append(f"Invalid marks for student {student_id}: {total_marks}")
                    continue
            except (ValueError, TypeError):
                errors.append(f"Invalid marks format for student {student_id}: {total_marks}")
                continue
            
            try:
                # Verify student exists and has registered for this unit
                student = Student.objects.get(id=student_id)
                semester_int = int(semester)
                registration_exists = RegisteredUnits.objects.filter(
                    student=student,
                    unit_code=unit_code,
                    semester=semester_int
                ).exists()
                
                if not registration_exists:
                    errors.append(f"Student {student.student_name} is not registered for this unit")
                    continue
                
                # Create or update result
                result, created = Result.objects.get_or_create(
                    studentID=student,
                    unit=unit,
                    semester=semester,
                    defaults={
                        'total_marks': total_marks,
                        'grade': grade
                    }
                )
                
                if not created:
                    # Update existing result
                    result.total_marks = total_marks
                    result.grade = grade
                    result.save()
                    updated_count += 1
                else:
                    saved_count += 1
                    
            except Student.DoesNotExist:
                errors.append(f"Student with ID {student_id} not found")
                continue
            except Exception as e:
                errors.append(f"Error saving result for student {student_id}: {str(e)}")
                continue
        
        response_data = {
            'success': True,
            'message': f'Results saved successfully. {saved_count} new results, {updated_count} updated.',
            'saved_count': saved_count,
            'updated_count': updated_count
        }
        
        if errors:
            response_data['errors'] = errors
            response_data['message'] += f' {len(errors)} errors occurred.'
        
        return JsonResponse(response_data)
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': 'Invalid JSON data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'Error saving results: {str(e)}'}, status=500) 