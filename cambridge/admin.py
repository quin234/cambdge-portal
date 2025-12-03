from django.contrib import admin
from django.shortcuts import render, redirect
from django.contrib import messages
from django.urls import path
from django.http import HttpResponse, JsonResponse
from django.contrib.admin.views.main import ChangeList
from django.utils.html import format_html
from django import forms
from django.contrib.admin.widgets import FilteredSelectMultiple
from django.contrib.admin import SimpleListFilter
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.utils import timezone
from .models import Course, Student, Unit, Result, Fee, HostelBooking, Teacher, TeacherUnitAssignment, CourseUnit, SystemSettings, TeacherAttendance, RegisteredUnits, Club, ClubJoinRequest, ClubMembership, StudentRegistration
import csv
import io
import json


# Custom filter for active assignments
class ActiveAssignmentFilter(SimpleListFilter):
    title = 'Assignment Status'
    parameter_name = 'assignment_status'

    def lookups(self, request, model_admin):
        return (
            ('active', 'Active'),
            ('inactive', 'Inactive'),
        )

    def queryset(self, request, queryset):
        if self.value() == 'active':
            return queryset.filter(is_active=True)
        if self.value() == 'inactive':
            return queryset.filter(is_active=False)

# Inline admin for TeacherUnitAssignment
class TeacherUnitAssignmentInline(admin.TabularInline):
    model = TeacherUnitAssignment
    extra = 1
    fields = ('unit', 'semester', 'is_active')
    autocomplete_fields = ['unit']

# Inline admin for CourseUnit
class CourseUnitInline(admin.TabularInline):
    model = CourseUnit
    extra = 1
    fields = ('unit', 'is_core')
    autocomplete_fields = ['unit']

# Custom form for Teacher with multi-select for units
class TeacherAdminForm(forms.ModelForm):
    units = forms.ModelMultipleChoiceField(
        queryset=Unit.objects.all(),
        required=False,
        widget=FilteredSelectMultiple(
            verbose_name='Units',
            is_stacked=False
        )
    )

    class Meta:
        model = Teacher
        fields = ('teacher_id', 'teacher_name', 'email', 'phone', 'department', 'password', 'is_active', 'units')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            # Set initial units for existing teacher
            self.fields['units'].initial = self.instance.units.all()

    def save(self, commit=True):
        teacher = super().save(commit=False)
        if commit:
            teacher.save()
            # Update many-to-many relationship
            teacher.units.set(self.cleaned_data['units'])
            
            # Create TeacherUnitAssignment records for newly assigned units
            if self.instance.pk:  # Only for existing teachers
                current_assignments = set(teacher.teacherunitassignment_set.values_list('unit__unit_code', flat=True))
                new_units = set(self.cleaned_data['units'].values_list('unit_code', flat=True))
                
                # Create assignments for new units that don't have assignments yet
                for unit in self.cleaned_data['units']:
                    if unit.unit_code not in current_assignments:
                        TeacherUnitAssignment.objects.create(
                            teacher=teacher,
                            unit=unit,
                            semester="Semester 1",  # Default semester
                            is_active=True
                        )
        return teacher

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('course_code', 'course_name', 'get_unit_count')
    search_fields = ('course_code', 'course_name')
    ordering = ('course_code',)
    inlines = [CourseUnitInline]
    change_list_template = 'admin/course_changelist.html'
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('import-csv/', self.import_csv, name='course_import_csv'),
            path('export-csv/', self.export_csv, name='course_export_csv'),
            path('download-skipped/', self.download_skipped, name='course_download_skipped'),
        ]
        return custom_urls + urls
    
    def import_csv(self, request):
        if request.method == 'POST':
            csv_file = request.FILES.get('csv_file')
            if not csv_file:
                messages.error(request, 'Please select a CSV file.')
                return render(request, 'admin/csv_upload_courses.html')
            
            if not csv_file.name.endswith('.csv'):
                messages.error(request, 'Please upload a valid CSV file.')
                return render(request, 'admin/csv_upload_courses.html')
            
            try:
                # Read CSV file
                decoded_file = csv_file.read().decode('utf-8')
                csv_data = csv.DictReader(io.StringIO(decoded_file))
                
                courses_created = 0
                courses_updated = 0
                errors = 0
                skipped_rows = []
                validation_errors = []
                
                for row_num, row in enumerate(csv_data, start=2):  # Start from 2 since row 1 is header
                    try:
                        # Validate required fields
                        required_fields = ['course_code', 'course_name']
                        missing_fields = [field for field in required_fields if not row.get(field, '').strip()]
                        
                        if missing_fields:
                            error_msg = f'Row {row_num}: Missing required fields: {", ".join(missing_fields)}'
                            validation_errors.append(error_msg)
                            skipped_rows.append({
                                'row': row_num,
                                'course_code': row.get('course_code', '').strip(),
                                'reason': error_msg
                            })
                            errors += 1
                            continue
                        
                        course_code = row['course_code'].strip()
                        course_name = row['course_name'].strip()
                        
                        # Check if course already exists
                        existing_course = Course.objects.filter(course_code=course_code).first()
                        
                        if existing_course:
                            # Update existing course
                            existing_course.course_name = course_name
                            existing_course.save()
                            courses_updated += 1
                        else:
                            # Create new course
                            course = Course.objects.create(
                                course_code=course_code,
                                course_name=course_name
                            )
                            courses_created += 1
                        
                    except Exception as e:
                        error_msg = f'Row {row_num}: Error processing row - {str(e)}'
                        validation_errors.append(error_msg)
                        skipped_rows.append({
                            'row': row_num,
                            'course_code': row.get('course_code', '').strip(),
                            'reason': error_msg
                        })
                        errors += 1
                
                # Display validation errors
                for error in validation_errors:
                    messages.warning(request, error)
                
                # Create detailed summary message
                summary_parts = []
                if courses_created > 0:
                    summary_parts.append(f'Created: {courses_created} courses')
                if courses_updated > 0:
                    summary_parts.append(f'Updated: {courses_updated} courses')
                if errors > 0:
                    summary_parts.append(f'Skipped: {errors} rows')
                
                summary_message = 'Import completed! ' + ', '.join(summary_parts)
                
                if courses_created > 0 or courses_updated > 0:
                    messages.success(request, summary_message)
                else:
                    messages.error(request, f'Import failed! No courses processed. Errors: {errors}')
                
                # Store skipped rows in session for potential download
                if skipped_rows:
                    request.session['skipped_rows'] = skipped_rows
                    messages.info(request, f'Download skipped rows report for detailed review.')
                
                return redirect('admin:cambridge_course_changelist')
                
            except Exception as e:
                messages.error(request, f'Error reading CSV file: {str(e)}')
        
        return render(request, 'admin/csv_upload_courses.html')
    
    def export_csv(self, request):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="courses_export.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['course_code', 'course_name'])
        
        courses = Course.objects.all().order_by('course_code')
        for course in courses:
            writer.writerow([
                course.course_code,
                course.course_name
            ])
        
        return response
    
    def download_skipped(self, request):
        """Download skipped rows report as CSV"""
        skipped_rows = request.session.get('skipped_rows', [])
        
        if not skipped_rows:
            messages.warning(request, 'No skipped rows report available.')
            return redirect('admin:cambridge_course_changelist')
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="skipped_rows_report.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['Row Number', 'Course Code', 'Reason'])
        
        for row_data in skipped_rows:
            writer.writerow([
                row_data['row'],
                row_data['course_code'],
                row_data['reason']
            ])
        
        # Clear the session data after download
        if 'skipped_rows' in request.session:
            del request.session['skipped_rows']
        
        return response
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('<int:course_id>/unit-assignment/', self.unit_assignment_view, name='course_unit_assignment'),
            path('<int:course_id>/assign-unit/', self.assign_unit, name='course_assign_unit'),
            path('<int:course_id>/remove-unit/', self.remove_unit, name='course_remove_unit'),
        ]
        return custom_urls + urls
    
    def get_unit_count(self, obj):
        return obj.units.count()
    get_unit_count.short_description = 'Units Count'
    
    def unit_assignment_view(self, request, course_id):
        """Custom view for unit assignment with dual-list interface"""
        course = self.get_object(request, course_id)
        if not course:
            return redirect('admin:cambridge_course_changelist')
        
        # Get all units and assigned units
        all_units = Unit.objects.all().order_by('unit_code')
        assigned_units = course.units.all()
        available_units = all_units.exclude(unit_code__in=assigned_units.values_list('unit_code', flat=True))
        
        context = {
            'course': course,
            'available_units': available_units,
            'assigned_units': assigned_units,
            'opts': self.model._meta,
            'title': f'Unit Assignment - {course.course_name}',
        }
        return render(request, 'admin/cambridge/course/unit_assignment.html', context)
    
    @method_decorator(csrf_exempt)
    def assign_unit(self, request, course_id):
        """API endpoint to assign a unit to a course"""
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Invalid request method'})
        
        try:
            data = json.loads(request.body)
            unit_code = data.get('unit_code')
            
            course = self.get_object(request, course_id)
            unit = Unit.objects.get(unit_code=unit_code)
            
            # Create CourseUnit assignment
            CourseUnit.objects.create(
                course=course,
                unit=unit,
                is_core=True  # Default to core unit
            )
            
            return JsonResponse({'success': True, 'message': f'Unit {unit.unit_code} assigned successfully'})
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
    
    @method_decorator(csrf_exempt)
    def remove_unit(self, request, course_id):
        """API endpoint to remove a unit from a course"""
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Invalid request method'})
        
        try:
            data = json.loads(request.body)
            unit_code = data.get('unit_code')
            
            course = self.get_object(request, course_id)
            unit = Unit.objects.get(unit_code=unit_code)
            
            # Remove CourseUnit assignment
            CourseUnit.objects.filter(course=course, unit=unit).delete()
            
            return JsonResponse({'success': True, 'message': f'Unit {unit.unit_code} removed successfully'})
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
    

    


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('studentID', 'student_name', 'course', 'county', 'duration', 'parent_guardian', 'admission_type', 'gender', 'current_semester', 'has_registered_next_semester')
    list_filter = ('course', 'county', 'duration', 'admission_type', 'gender', 'current_semester', 'has_registered_next_semester')
    search_fields = ('studentID', 'student_name', 'student_contact')
    ordering = ('student_name',)
    autocomplete_fields = ['course']
    change_list_template = 'admin/student_profile_changelist.html'
    readonly_fields = ('next_semester_registration_date',)
    fieldsets = (
        ('Basic Information', {
            'fields': ('studentID', 'student_name', 'student_contact', 'course', 'county', 'duration', 'parent_guardian')
        }),
        ('Academic Information', {
            'fields': ('admission_type', 'gender', 'current_semester', 'has_registered_next_semester', 'next_semester_registration_date')
        }),
        ('Account Settings', {
            'fields': ('password',)
        }),
    )
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('upload-csv/', self.import_csv, name='student_import_csv'),
            path('export-csv/', self.export_csv, name='student_export_csv'),
            path('download-skipped/', self.download_skipped, name='student_download_skipped'),
        ]
        return custom_urls + urls
    
    def import_csv(self, request):
        if request.method == 'POST':
            csv_file = request.FILES.get('csv_file')
            if not csv_file:
                messages.error(request, 'Please select a CSV file.')
                return render(request, 'admin/csv_upload_students.html')
            
            if not csv_file.name.endswith('.csv'):
                messages.error(request, 'Please upload a valid CSV file.')
                return render(request, 'admin/csv_upload_students.html')
            
            try:
                # Read CSV file
                decoded_file = csv_file.read().decode('utf-8')
                csv_data = csv.DictReader(io.StringIO(decoded_file))
                
                students_created = 0
                students_updated = 0
                errors = 0
                skipped_rows = []
                validation_errors = []
                
                for row_num, row in enumerate(csv_data, start=2):  # Start from 2 since row 1 is header
                    try:
                        # Validate required fields (only these cannot be empty)
                        required_fields = ['studentID', 'student_name', 'course', 'study_session']
                        missing_fields = [field for field in required_fields if not row.get(field, '').strip()]
                        
                        if missing_fields:
                            error_msg = f'Row {row_num}: Missing required fields: {", ".join(missing_fields)}'
                            validation_errors.append(error_msg)
                            skipped_rows.append({
                                'row': row_num,
                                'studentID': row.get('studentID', '').strip(),
                                'reason': error_msg
                            })
                            errors += 1
                            continue
                        
                        student_id = row['studentID'].strip()
                        student_name = row['student_name'].strip()
                        course_code = row['course'].strip()
                        study_session = row['study_session'].strip()
                        
                        # Get optional fields with defaults
                        student_contact = row.get('student_contact', '').strip() or 'N/A'
                        county = row.get('county', '').strip() or 'N/A'
                        duration = row.get('duration', '').strip() or '2'
                        password = row.get('password', '').strip() or '123456'
                        current_semester = row.get('current_semester', '').strip() or 'Semester 1'
                        
                        # Validate course exists
                        try:
                            course = Course.objects.get(course_code=course_code)
                        except Course.DoesNotExist:
                            error_msg = f'Row {row_num}: Course "{course_code}" not found - skipping record'
                            validation_errors.append(error_msg)
                            skipped_rows.append({
                                'row': row_num,
                                'studentID': student_id,
                                'reason': error_msg
                            })
                            errors += 1
                            continue
                        
                        # Validate duration is a number
                        try:
                            duration_int = int(duration)
                            if duration_int < 1 or duration_int > 10:  # Reasonable range
                                error_msg = f'Row {row_num}: Duration "{duration}" is not in valid range (1-10)'
                                validation_errors.append(error_msg)
                                skipped_rows.append({
                                    'row': row_num,
                                    'studentID': student_id,
                                    'reason': error_msg
                                })
                                errors += 1
                                continue
                        except ValueError:
                            error_msg = f'Row {row_num}: Duration "{duration}" is not a valid number'
                            validation_errors.append(error_msg)
                            skipped_rows.append({
                                'row': row_num,
                                'studentID': student_id,
                                'reason': error_msg
                            })
                            errors += 1
                            continue
                        
                        # Validate study session format (Morning, Evening, Full Time, etc.)
                        valid_sessions = ['Morning', 'Evening', 'Full Time', 'Part Time', 'Weekend']
                        if study_session not in valid_sessions:
                            error_msg = f'Row {row_num}: Study session "{study_session}" is not valid. Must be one of: {", ".join(valid_sessions)}'
                            validation_errors.append(error_msg)
                            skipped_rows.append({
                                'row': row_num,
                                'studentID': student_id,
                                'reason': error_msg
                            })
                            errors += 1
                            continue
                        
                        # Validate current semester format (1-6)
                        try:
                            semester_num = int(current_semester)
                            if semester_num < 1 or semester_num > 6:
                                error_msg = f'Row {row_num}: Current semester "{current_semester}" is not valid. Must be between 1 and 6'
                                validation_errors.append(error_msg)
                                skipped_rows.append({
                                    'row': row_num,
                                    'studentID': student_id,
                                    'reason': error_msg
                                })
                                errors += 1
                                continue
                        except ValueError:
                            error_msg = f'Row {row_num}: Current semester "{current_semester}" is not a valid number. Must be between 1 and 6'
                            validation_errors.append(error_msg)
                            skipped_rows.append({
                                'row': row_num,
                                'studentID': student_id,
                                'reason': error_msg
                            })
                            errors += 1
                            continue
                        
                        # Check if student already exists
                        existing_student = Student.objects.filter(studentID=student_id).first()
                        
                        if existing_student:
                            # Update existing student
                            existing_student.student_name = student_name
                            existing_student.student_contact = student_contact
                            existing_student.course = course
                            existing_student.county = county
                            existing_student.duration = duration_int
                            existing_student.study_session = study_session
                            existing_student.current_semester = current_semester
                            existing_student.password = password
                            existing_student.save()
                            students_updated += 1
                        else:
                            # Create new student
                            student = Student.objects.create(
                                studentID=student_id,
                                student_name=student_name,
                                student_contact=student_contact,
                                course=course,
                                county=county,
                                duration=duration_int,
                                study_session=study_session,
                                current_semester=current_semester,
                                password=password
                            )
                            students_created += 1
                        
                    except Exception as e:
                        validation_errors.append(f'Row {row_num}: Error processing row - {str(e)}')
                        errors += 1
                
                # Display validation errors
                for error in validation_errors:
                    messages.warning(request, error)
                
                # Create detailed summary message
                summary_parts = []
                if students_created > 0:
                    summary_parts.append(f'Created: {students_created} students')
                if students_updated > 0:
                    summary_parts.append(f'Updated: {students_updated} students')
                if errors > 0:
                    summary_parts.append(f'Skipped: {errors} rows')
                
                summary_message = 'Import completed! ' + ', '.join(summary_parts)
                
                if students_created > 0 or students_updated > 0:
                    messages.success(request, summary_message)
                else:
                    messages.error(request, f'Import failed! No students processed. Errors: {errors}')
                
                # Store skipped rows in session for potential download
                if skipped_rows:
                    request.session['skipped_rows'] = skipped_rows
                    messages.info(request, f'Download skipped rows report for detailed review.')
                
                return redirect('admin:cambridge_student_changelist')
                
            except Exception as e:
                messages.error(request, f'Error reading CSV file: {str(e)}')
        
        return render(request, 'admin/csv_upload_students.html')
    
    def export_csv(self, request):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="students_export.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['studentID', 'student_name', 'course', 'study_session', 'current_semester', 'student_contact', 'county', 'duration', 'password'])
        
        students = Student.objects.select_related('course').all()
        for student in students:
            writer.writerow([
                student.studentID,
                student.student_name,
                student.course.course_code,
                student.study_session,
                student.current_semester,
                student.student_contact,
                student.county,
                student.duration,
                student.password
            ])
        
        return response
    
    def download_skipped(self, request):
        """Download skipped rows report as CSV"""
        skipped_rows = request.session.get('skipped_rows', [])
        
        if not skipped_rows:
            messages.warning(request, 'No skipped rows report available.')
            return redirect('admin:cambridge_student_changelist')
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="skipped_rows_report.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['Row Number', 'Student ID', 'Reason'])
        
        for row_data in skipped_rows:
            writer.writerow([
                row_data['row'],
                row_data['studentID'],
                row_data['reason']
            ])
        
        # Clear the session data after download
        if 'skipped_rows' in request.session:
            del request.session['skipped_rows']
        
        return response

@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ('unit_code', 'unit_name', 'get_course_count', 'get_teacher_count')
    search_fields = ('unit_code', 'unit_name')
    ordering = ('unit_code',)
    change_list_template = 'admin/unit_changelist.html'
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('import-csv/', self.import_csv, name='unit_import_csv'),
            path('export-csv/', self.export_csv, name='unit_export_csv'),
            path('download-skipped/', self.download_skipped, name='unit_download_skipped'),
        ]
        return custom_urls + urls
    
    def import_csv(self, request):
        if request.method == 'POST':
            csv_file = request.FILES.get('csv_file')
            if not csv_file:
                messages.error(request, 'Please select a CSV file.')
                return render(request, 'admin/csv_upload_units.html')
            
            if not csv_file.name.endswith('.csv'):
                messages.error(request, 'Please upload a valid CSV file.')
                return render(request, 'admin/csv_upload_units.html')
            
            try:
                # Read CSV file
                decoded_file = csv_file.read().decode('utf-8')
                csv_data = csv.DictReader(io.StringIO(decoded_file))
                
                units_created = 0
                units_updated = 0
                errors = 0
                skipped_rows = []
                validation_errors = []
                
                for row_num, row in enumerate(csv_data, start=2):  # Start from 2 since row 1 is header
                    try:
                        # Validate required fields
                        required_fields = ['unit_code', 'unit_name']
                        missing_fields = [field for field in required_fields if not row.get(field, '').strip()]
                        
                        if missing_fields:
                            error_msg = f'Row {row_num}: Missing required fields: {", ".join(missing_fields)}'
                            validation_errors.append(error_msg)
                            skipped_rows.append({
                                'row': row_num,
                                'unit_code': row.get('unit_code', '').strip(),
                                'reason': error_msg
                            })
                            errors += 1
                            continue
                        
                        unit_code = row['unit_code'].strip()
                        unit_name = row['unit_name'].strip()
                        
                        # Check if unit already exists
                        existing_unit = Unit.objects.filter(unit_code=unit_code).first()
                        
                        if existing_unit:
                            # Update existing unit
                            existing_unit.unit_name = unit_name
                            existing_unit.save()
                            units_updated += 1
                        else:
                            # Create new unit
                            unit = Unit.objects.create(
                                unit_code=unit_code,
                                unit_name=unit_name
                            )
                            units_created += 1
                        
                    except Exception as e:
                        error_msg = f'Row {row_num}: Error processing row - {str(e)}'
                        validation_errors.append(error_msg)
                        skipped_rows.append({
                            'row': row_num,
                            'unit_code': row.get('unit_code', '').strip(),
                            'reason': error_msg
                        })
                        errors += 1
                
                # Display validation errors
                for error in validation_errors:
                    messages.warning(request, error)
                
                # Create detailed summary message
                summary_parts = []
                if units_created > 0:
                    summary_parts.append(f'Created: {units_created} units')
                if units_updated > 0:
                    summary_parts.append(f'Updated: {units_updated} units')
                if errors > 0:
                    summary_parts.append(f'Skipped: {errors} rows')
                
                summary_message = 'Import completed! ' + ', '.join(summary_parts)
                
                if units_created > 0 or units_updated > 0:
                    messages.success(request, summary_message)
                else:
                    messages.error(request, f'Import failed! No units processed. Errors: {errors}')
                
                # Store skipped rows in session for potential download
                if skipped_rows:
                    request.session['skipped_rows'] = skipped_rows
                    messages.info(request, f'Download skipped rows report for detailed review.')
                
                return redirect('admin:cambridge_unit_changelist')
                
            except Exception as e:
                messages.error(request, f'Error reading CSV file: {str(e)}')
        
        return render(request, 'admin/csv_upload_units.html')
    
    def export_csv(self, request):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="units_export.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['unit_code', 'unit_name'])
        
        units = Unit.objects.all().order_by('unit_code')
        for unit in units:
            writer.writerow([
                unit.unit_code,
                unit.unit_name
            ])
        
        return response
    
    def download_skipped(self, request):
        """Download skipped rows report as CSV"""
        skipped_rows = request.session.get('skipped_rows', [])
        
        if not skipped_rows:
            messages.warning(request, 'No skipped rows report available.')
            return redirect('admin:cambridge_unit_changelist')
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="skipped_rows_report.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['Row Number', 'Unit Code', 'Reason'])
        
        for row_data in skipped_rows:
            writer.writerow([
                row_data['row'],
                row_data['unit_code'],
                row_data['reason']
            ])
        
        # Clear the session data after download
        if 'skipped_rows' in request.session:
            del request.session['skipped_rows']
        
        return response
    
    def get_course_count(self, obj):
        return obj.courses.count()
    get_course_count.short_description = 'Courses Count'
    
    def get_teacher_count(self, obj):
        return obj.teachers.count()
    get_teacher_count.short_description = 'Teachers Count'

@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ('studentID', 'unit', 'semester', 'total_marks', 'grade')
    list_filter = ('unit', 'semester', 'grade')
    search_fields = ('studentID__studentID', 'studentID__student_name', 'unit__unit_code', 'unit__unit_name')
    ordering = ('-semester', 'unit__unit_code', 'studentID__student_name')
    list_per_page = 50  # Show 50 items per page to reduce form fields
    list_max_show_all = 200  # Limit "show all" to 200 items
    autocomplete_fields = ['studentID', 'unit']
    
    def changelist_view(self, request, extra_context=None):
        """Add import/export buttons to the changelist view"""
        extra_context = extra_context or {}
        extra_context['show_import_export'] = True
        return super().changelist_view(request, extra_context)
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('import-csv/', self.import_csv, name='cambridge_result_import_csv'),
            path('export-csv/', self.export_csv, name='cambridge_result_export_csv'),
        ]
        return custom_urls + urls
    
    def import_csv(self, request):
        if request.method == 'POST':
            csv_file = request.FILES.get('csv_file')
            if not csv_file:
                messages.error(request, 'Please select a CSV file.')
                return render(request, 'admin/csv_upload_results.html')
            
            if not csv_file.name.endswith('.csv'):
                messages.error(request, 'Please upload a valid CSV file.')
                return render(request, 'admin/csv_upload_results.html')
            
            try:
                # Read CSV file
                decoded_file = csv_file.read().decode('utf-8')
                csv_data = csv.DictReader(io.StringIO(decoded_file))
                
                results_created = 0
                results_updated = 0
                errors = 0
                
                for row in csv_data:
                    try:
                        # Get student
                        student = Student.objects.get(studentID=row['StudentID'])
                        
                        # Get unit
                        unit = Unit.objects.get(unit_code=row['UnitCode'])
                        
                        # Check if result already exists
                        result, created = Result.objects.get_or_create(
                            studentID=student,
                            unit=unit,
                            semester=row['Term'],
                            defaults={
                                'total_marks': int(row['Total']),
                                'grade': row['Grade']
                            }
                        )
                        
                        if not created:
                            # Update existing result
                            result.total_marks = int(row['Total'])
                            result.grade = row['Grade']
                            result.save()
                            results_updated += 1
                        else:
                            results_created += 1
                            
                    except Student.DoesNotExist:
                        errors += 1
                        messages.warning(request, f'Student not found: {row["StudentID"]}')
                    except Unit.DoesNotExist:
                        errors += 1
                        messages.warning(request, f'Unit not found: {row["UnitCode"]}')
                    except ValueError:
                        errors += 1
                        messages.warning(request, f'Invalid total marks for {row["StudentID"]} - {row["UnitCode"]}')
                    except Exception as e:
                        errors += 1
                        messages.warning(request, f'Error processing row: {str(e)}')
                
                messages.success(request, f'Import completed! Created: {results_created}, Updated: {results_updated}, Errors: {errors}')
                return redirect('admin:cambridge_result_changelist')
                
            except Exception as e:
                messages.error(request, f'Error reading CSV file: {str(e)}')
        
        return render(request, 'admin/csv_upload_results.html')
    
    def export_csv(self, request):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="results_export.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['StudentID', 'UnitCode', 'Total', 'Grade', 'Term'])
        
        results = Result.objects.select_related('studentID', 'unit').all()
        for result in results:
            writer.writerow([
                result.studentID.studentID,
                result.unit.unit_code,
                result.total_marks,
                result.grade,
                result.semester
            ])
        
        return response

@admin.register(Fee)
class FeeAdmin(admin.ModelAdmin):
    list_display = ('student', 'term', 'amount_due', 'amount_paid', 'balance', 'payment_status', 'due_date')
    list_filter = ('term', 'is_paid', 'due_date')
    search_fields = ('student__studentID', 'student__student_name')
    ordering = ('term', 'student__student_name')
    readonly_fields = ('balance', 'payment_status')
    autocomplete_fields = ['student']

@admin.register(HostelBooking)
class HostelBookingAdmin(admin.ModelAdmin):
    list_display = ('student', 'term', 'is_booked', 'room_type', 'hostel_fee', 'booking_date')
    list_filter = ('term', 'is_booked', 'room_type')
    search_fields = ('student__studentID', 'student__student_name')
    ordering = ('term', 'student__student_name')
    autocomplete_fields = ['student']
    actions = ['export_bookings_csv']

    def export_bookings_csv(self, request, queryset):
        """Admin action to export selected HostelBooking records as CSV containing studentID and student_name."""
        # Prepare CSV response
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="hostel_bookings_export.csv"'

        writer = csv.writer(response)
        # Header row
        writer.writerow(['studentID', 'student_name', 'term', 'is_booked', 'booking_date'])

        for booking in queryset.select_related('student').order_by('term', 'student__student_name'):
            student = booking.student
            writer.writerow([
                getattr(student, 'studentID', ''),
                getattr(student, 'student_name', ''),
                booking.term,
                'Yes' if booking.is_booked else 'No',
                booking.booking_date.strftime('%Y-%m-%d %H:%M:%S') if booking.booking_date else ''
            ])

        return response
    export_bookings_csv.short_description = "Export selected bookings to CSV (studentID, name)"

@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    form = TeacherAdminForm
    list_display = ('teacher_id', 'teacher_name', 'email', 'department', 'is_active', 'get_unit_count')
    list_filter = ('department', 'is_active')
    search_fields = ('teacher_id', 'teacher_name', 'email')
    ordering = ('teacher_name',)
    inlines = [TeacherUnitAssignmentInline]
    fieldsets = (
        ('Basic Information', {
            'fields': ('teacher_id', 'teacher_name', 'email', 'phone', 'department')
        }),
        ('Account Settings', {
            'fields': ('password', 'is_active')
        }),
    )
    actions = ['bulk_assign_units', 'bulk_deactivate_assignments']
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('<int:teacher_id>/unit-assignment/', self.unit_assignment_view, name='teacher_unit_assignment'),
            path('<int:teacher_id>/assign-unit/', self.assign_unit, name='teacher_assign_unit'),
            path('<int:teacher_id>/remove-unit/', self.remove_unit, name='teacher_remove_unit'),
        ]
        return custom_urls + urls
    
    def unit_assignment_view(self, request, teacher_id):
        """Custom view for unit assignment with dual-list interface"""
        teacher = self.get_object(request, teacher_id)
        if not teacher:
            return redirect('admin:cambridge_teacher_changelist')
        
        # Get all units and assigned units
        all_units = Unit.objects.all().order_by('unit_code')
        assigned_units = teacher.units.all()
        available_units = all_units.exclude(unit_code__in=assigned_units.values_list('unit_code', flat=True))
        
        context = {
            'teacher': teacher,
            'available_units': available_units,
            'assigned_units': assigned_units,
            'opts': self.model._meta,
            'title': f'Unit Assignment - {teacher.teacher_name}',
        }
        return render(request, 'admin/cambridge/teacher/unit_assignment.html', context)
    
    @method_decorator(csrf_exempt)
    def assign_unit(self, request, teacher_id):
        """API endpoint to assign a unit to a teacher"""
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Invalid request method'})
        
        try:
            data = json.loads(request.body)
            unit_code = data.get('unit_code')
            
            teacher = self.get_object(request, teacher_id)
            unit = Unit.objects.get(unit_code=unit_code)
            
            # Create TeacherUnitAssignment
            TeacherUnitAssignment.objects.create(
                teacher=teacher,
                unit=unit,
                semester="Semester 1",  # Default semester
                is_active=True
            )
            
            return JsonResponse({'success': True, 'message': f'Unit {unit.unit_code} assigned successfully'})
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
    
    @method_decorator(csrf_exempt)
    def remove_unit(self, request, teacher_id):
        """API endpoint to remove a unit from a teacher"""
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Invalid request method'})
        
        try:
            data = json.loads(request.body)
            unit_code = data.get('unit_code')
            
            teacher = self.get_object(request, teacher_id)
            unit = Unit.objects.get(unit_code=unit_code)
            
            # Remove TeacherUnitAssignment
            TeacherUnitAssignment.objects.filter(teacher=teacher, unit=unit).delete()
            
            return JsonResponse({'success': True, 'message': f'Unit {unit.unit_code} removed successfully'})
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
    
    def get_unit_count(self, obj):
        return obj.units.count()
    get_unit_count.short_description = 'Units Assigned'
    
    def bulk_assign_units(self, request, queryset):
        """Bulk assign units to selected teachers"""
        if 'apply' in request.POST:
            unit_ids = request.POST.getlist('units')
            semester = request.POST.get('semester')
            
            if not unit_ids or not semester:
                messages.error(request, 'Please select units and semester.')
                return
            
            assignments_created = 0
            for teacher in queryset:
                for unit_id in unit_ids:
                    unit = Unit.objects.get(pk=unit_id)
                    assignment, created = TeacherUnitAssignment.objects.get_or_create(
                        teacher=teacher,
                        unit=unit,
                        semester=semester,
                        defaults={'is_active': True}
                    )
                    if created:
                        assignments_created += 1
            
            messages.success(request, f'Successfully created {assignments_created} unit assignments.')
            return
        
        units = Unit.objects.all()
        return render(request, 'admin/bulk_assign_units.html', {
            'teachers': queryset,
            'units': units,
            'title': 'Bulk Assign Units to Teachers'
        })
    bulk_assign_units.short_description = "Bulk assign units to selected teachers"
    
    def bulk_deactivate_assignments(self, request, queryset):
        """Bulk deactivate assignments for selected teachers"""
        updated = 0
        for teacher in queryset:
            count = teacher.teacherunitassignment_set.filter(is_active=True).update(is_active=False)
            updated += count
        
        messages.success(request, f'Successfully deactivated {updated} assignments.')
    bulk_deactivate_assignments.short_description = "Deactivate all assignments for selected teachers"

@admin.register(TeacherUnitAssignment)
class TeacherUnitAssignmentAdmin(admin.ModelAdmin):
    list_display = ('teacher', 'unit', 'semester', 'is_active', 'assigned_date')
    list_filter = (ActiveAssignmentFilter, 'semester', 'is_active', 'assigned_date', 'teacher__department')
    search_fields = ('teacher__teacher_id', 'teacher__teacher_name', 'unit__unit_code', 'unit__unit_name')
    ordering = ('semester', 'teacher__teacher_name')
    autocomplete_fields = ['teacher', 'unit']
    list_editable = ('is_active',)
    actions = ['bulk_activate', 'bulk_deactivate']
    
    def bulk_activate(self, request, queryset):
        updated = queryset.update(is_active=True)
        messages.success(request, f'Successfully activated {updated} assignments.')
    bulk_activate.short_description = "Activate selected assignments"
    
    def bulk_deactivate(self, request, queryset):
        updated = queryset.update(is_active=False)
        messages.success(request, f'Successfully deactivated {updated} assignments.')
    bulk_deactivate.short_description = "Deactivate selected assignments"

@admin.register(CourseUnit)
class CourseUnitAdmin(admin.ModelAdmin):
    list_display = ('course', 'unit', 'is_core')
    list_filter = ('is_core', 'course')
    search_fields = ('course__course_code', 'course__course_name', 'unit__unit_code', 'unit__unit_name')
    ordering = ('course__course_name', 'unit__unit_code')
    autocomplete_fields = ['course', 'unit']
    list_editable = ('is_core',)
    actions = ['bulk_make_core', 'bulk_make_elective']
    
    def bulk_make_core(self, request, queryset):
        updated = queryset.update(is_core=True)
        messages.success(request, f'Successfully made {updated} units core units.')
    bulk_make_core.short_description = "Make selected units core units"
    
    def bulk_make_elective(self, request, queryset):
        updated = queryset.update(is_core=False)
        messages.success(request, f'Successfully made {updated} units elective units.')
    bulk_make_elective.short_description = "Make selected units elective units"



    
    def has_delete_permission(self, request, obj=None):
        # Prevent deletion of system settings
        return False


@admin.register(SystemSettings)
class SystemSettingsAdmin(admin.ModelAdmin):
    list_display = ('id', 'nominal_roll_signing_enabled', 'max_semester_limit', 'teacher_self_assignment_enabled', 'updated_at')
    list_editable = ('nominal_roll_signing_enabled', 'max_semester_limit', 'teacher_self_assignment_enabled')
    readonly_fields = ('created_at', 'updated_at')
    list_display_links = ('id',)
    
    def has_add_permission(self, request):
        # Only allow one system settings instance
        return not SystemSettings.objects.exists()

@admin.register(TeacherAttendance)
class TeacherAttendanceAdmin(admin.ModelAdmin):
    list_display = ('teacher', 'login_time', 'logout_time', 'get_duration', 'get_status')
    list_filter = ('login_time', 'teacher__department', 'teacher')
    search_fields = ('teacher__teacher_id', 'teacher__teacher_name')
    ordering = ('-login_time',)
    readonly_fields = ('created_at', 'updated_at')
    autocomplete_fields = ['teacher']
    date_hierarchy = 'login_time'
    change_list_template = 'admin/teacher_attendance_changelist.html'
    
    def get_duration(self, obj):
        """Calculate and display the duration of attendance"""
        if obj.logout_time:
            duration = obj.logout_time - obj.login_time
            hours = duration.total_seconds() / 3600
            return f"{hours:.1f} hours"
        return "Currently signed in"
    get_duration.short_description = 'Duration'
    
    def get_status(self, obj):
        """Display attendance status"""
        if obj.logout_time:
            return format_html('<span style="color: green;">✓ Signed Out</span>')
        else:
            return format_html('<span style="color: orange;">● Signed In</span>')
    get_status.short_description = 'Status'
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('attendance-report/', self.attendance_report_view, name='teacher_attendance_report'),
            path('generate-report/', self.generate_attendance_report, name='generate_attendance_report'),
        ]
        return custom_urls + urls
    
    def attendance_report_view(self, request):
        """View for the attendance report form"""
        context = {
            'title': 'Teacher Attendance Report',
            'opts': self.model._meta,
        }
        return render(request, 'admin/teacher_attendance_report.html', context)
    
    def generate_attendance_report(self, request):
        """Generate attendance report for selected week"""
        from django.utils import timezone
        from datetime import datetime, timedelta
        
        if request.method == 'POST':
            # Get the selected week start date
            week_start_str = request.POST.get('week_start')
            
            try:
                # Parse the date
                week_start = datetime.strptime(week_start_str, '%Y-%m-%d').date()
                
                # Calculate week end (Sunday)
                week_end = week_start + timedelta(days=6)
                
                # Get attendance records for the selected week only
                attendance_records = TeacherAttendance.objects.filter(
                    attendance_date__gte=week_start,
                    attendance_date__lte=week_end
                ).select_related('teacher').order_by('teacher__teacher_name', 'attendance_date')
                
                # Create week days list for reference
                week_days = []
                current_date = week_start
                day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
                
                for i in range(7):
                    week_days.append({
                        'date': current_date,
                        'day_name': day_names[i],
                        'day_number': i
                    })
                    current_date += timedelta(days=1)
                
                context = {
                    'title': 'Teacher Attendance Report',
                    'opts': self.model._meta,
                    'week_start': week_start,
                    'week_end': week_end,
                    'week_days': week_days,
                    'attendance_records': attendance_records,
                    'is_print_view': True,
                    'today': timezone.now().date(),
                }
                
                return render(request, 'admin/teacher_attendance_report_print.html', context)
                
            except (ValueError, TypeError) as e:
                messages.error(request, f'Invalid date format: {e}')
                return redirect('admin:cambridge_teacherattendance_changelist')
        
        return redirect('admin:cambridge_teacherattendance_changelist')
    
    def has_add_permission(self, request):
        # Prevent manual creation of attendance records
        return False
    
    def has_change_permission(self, request, obj=None):
        # Allow viewing but not editing
        return False


@admin.register(RegisteredUnits)
class RegisteredUnitsAdmin(admin.ModelAdmin):
    list_display = ('student', 'unit_code', 'semester', 'registration_date')
    list_filter = ('semester', 'registration_date', 'unit_code')
    search_fields = ('student__student_name', 'student__studentID', 'unit_code')
    ordering = ('student', 'semester', 'unit_code')
    readonly_fields = ('registration_date',)
    autocomplete_fields = ['student']
    date_hierarchy = 'registration_date'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('student')
    
    def get_student_name(self, obj):
        return obj.student.student_name
    get_student_name.short_description = 'Student Name'
    get_student_name.admin_order_field = 'student__student_name'
    
    def get_unit_name(self, obj):
        return obj.unit.unit_name
    get_unit_name.short_description = 'Unit Name'
    get_unit_name.admin_order_field = 'unit_code'


# Club Admin Classes
@admin.register(Club)
class ClubAdmin(admin.ModelAdmin):
    list_display = ('name', 'patron', 'is_active', 'get_members_count', 'get_pending_requests_count', 'created_at')
    list_filter = ('is_active', 'patron', 'created_at')
    search_fields = ('name', 'description', 'patron__teacher_name')
    ordering = ('name',)
    autocomplete_fields = ['patron']
    readonly_fields = ('created_at', 'updated_at', 'get_members_count', 'get_pending_requests_count')
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'description', 'logo')
        }),
        ('Management', {
            'fields': ('patron', 'is_active')
        }),
        ('Statistics', {
            'fields': ('get_members_count', 'get_pending_requests_count'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_members_count(self, obj):
        return obj.get_members_count()
    get_members_count.short_description = 'Active Members'
    
    def get_pending_requests_count(self, obj):
        return obj.get_pending_requests_count()
    get_pending_requests_count.short_description = 'Pending Requests'


class ClubMembershipInline(admin.TabularInline):
    model = ClubMembership
    extra = 0
    readonly_fields = ('joined_at', 'left_at')
    fields = ('student', 'is_active', 'joined_at', 'left_at')
    autocomplete_fields = ['student']


@admin.register(ClubJoinRequest)
class ClubJoinRequestAdmin(admin.ModelAdmin):
    list_display = ('student', 'club', 'status', 'created_at', 'reviewed_by', 'reviewed_at')
    list_filter = ('status', 'club', 'created_at', 'reviewed_at')
    search_fields = ('student__student_name', 'student__studentID', 'club__name', 'review_notes')
    ordering = ('-created_at',)
    autocomplete_fields = ['student', 'club', 'reviewed_by']
    readonly_fields = ('created_at', 'reviewed_at')
    list_editable = ('status',)
    actions = ['approve_requests', 'reject_requests']
    
    fieldsets = (
        ('Request Information', {
            'fields': ('student', 'club', 'interest_reason', 'status')
        }),
        ('Review Information', {
            'fields': ('reviewed_by', 'review_notes', 'reviewed_at')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        """Override save to set reviewed_by and reviewed_at when status changes"""
        if change and 'status' in form.changed_data:
            # Try to get Teacher instance from User, or set to None if not found
            try:
                teacher = Teacher.objects.get(teacher_id=request.user.username)
                obj.reviewed_by = teacher
            except Teacher.DoesNotExist:
                obj.reviewed_by = None
            obj.reviewed_at = timezone.now()
        super().save_model(request, obj, form, change)
    
    def approve_requests(self, request, queryset):
        """Admin action to approve selected requests"""
        updated = 0
        for request_obj in queryset.filter(status='pending'):
            request_obj.status = 'accepted'
            # Try to get Teacher instance from User, or set to None if not found
            try:
                teacher = Teacher.objects.get(teacher_id=request.user.username)
                request_obj.reviewed_by = teacher
            except Teacher.DoesNotExist:
                request_obj.reviewed_by = None
            request_obj.reviewed_at = timezone.now()
            request_obj.save()
            updated += 1
        
        messages.success(request, f'Successfully approved {updated} club join requests.')
    approve_requests.short_description = "Approve selected requests"
    
    def reject_requests(self, request, queryset):
        """Admin action to reject selected requests"""
        updated = 0
        for request_obj in queryset.filter(status='pending'):
            request_obj.status = 'rejected'
            # Try to get Teacher instance from User, or set to None if not found
            try:
                teacher = Teacher.objects.get(teacher_id=request.user.username)
                request_obj.reviewed_by = teacher
            except Teacher.DoesNotExist:
                request_obj.reviewed_by = None
            request_obj.reviewed_at = timezone.now()
            request_obj.save()
            updated += 1
        
        messages.success(request, f'Successfully rejected {updated} club join requests.')
    reject_requests.short_description = "Reject selected requests"


@admin.register(ClubMembership)
class ClubMembershipAdmin(admin.ModelAdmin):
    list_display = ('student', 'club', 'is_active', 'joined_at', 'left_at')
    list_filter = ('is_active', 'club', 'joined_at', 'left_at')
    search_fields = ('student__student_name', 'student__studentID', 'club__name')
    ordering = ('-joined_at',)
    autocomplete_fields = ['student', 'club', 'join_request']
    readonly_fields = ('joined_at', 'left_at')
    list_editable = ('is_active',)
    actions = ['deactivate_memberships', 'activate_memberships']
    
    fieldsets = (
        ('Membership Information', {
            'fields': ('student', 'club', 'join_request', 'is_active')
        }),
        ('Timestamps', {
            'fields': ('joined_at', 'left_at'),
            'classes': ('collapse',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        """Override save to set left_at when deactivating membership"""
        if change and 'is_active' in form.changed_data and not obj.is_active:
            obj.left_at = timezone.now()
        super().save_model(request, obj, form, change)
    
    def deactivate_memberships(self, request, queryset):
        """Admin action to deactivate selected memberships"""
        updated = 0
        for membership in queryset.filter(is_active=True):
            membership.leave_club()
            updated += 1
        
        messages.success(request, f'Successfully deactivated {updated} club memberships.')
    deactivate_memberships.short_description = "Deactivate selected memberships"
    
    def activate_memberships(self, request, queryset):
        """Admin action to activate selected memberships"""
        updated = queryset.filter(is_active=False).update(is_active=True, left_at=None)
        messages.success(request, f'Successfully activated {updated} club memberships.')
    activate_memberships.short_description = "Activate selected memberships"


@admin.register(StudentRegistration)
class StudentRegistrationAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'phone_number', 'gender', 'location', 'course', 'kcse_grade', 'created_at')
    list_filter = ('gender', 'course', 'created_at')
    search_fields = ('full_name', 'phone_number', 'location', 'course', 'kcse_grade')
    ordering = ('-created_at',)
    readonly_fields = ('created_at',)