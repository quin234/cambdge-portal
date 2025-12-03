from django import forms
from django.contrib.auth.models import User, Group
from django.db.models import Q
from .models import Student, Course, Unit, CourseUnit, RegisteredUnits
from .models import LecturerEvaluation, Teacher, TeacherUnitAssignment
from .models import Club, ClubJoinRequest, ClubMembership


class ReceptionistLoginForm(forms.Form):
    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput())


class StudentRegistrationForm(forms.ModelForm):
    """Form for receptionist to register a new student (no unit assignment)."""

    class Meta:
        model = Student
        fields = [
            'studentID', 'student_name', 'student_contact', 'course', 'county',
            'duration', 'parent_guardian', 'admission_type', 'gender', 'password'
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Sort course choices for easier selection
        self.fields['course'].queryset = Course.objects.all().order_by('course_name', 'course_code')

    def clean(self):
        cleaned = super().clean()
        return cleaned

    def save(self, commit=True):
        student = super().save(commit=False)
        # Automatically set semester to 1 and check nominal roll for new students
        student.current_semester = 1
        student.has_registered_next_semester = True
        if commit:
            student.save()
        return student


# Lecturer Evaluation Form
class LecturerEvaluationForm(forms.ModelForm):
    lecturer = forms.ModelChoiceField(
        queryset=Teacher.objects.all(),
        label='Lecturer',
        required=True
    )

    class Meta:
        model = LecturerEvaluation
        fields = [
            'lecturer',
            'dressing_code',
            'content_delivery',
            'support_approachability',
            'class_management',
            'communication_skills',
            'comments',
        ]
        widgets = {
            'dressing_code': forms.RadioSelect(choices=[(i, str(i)) for i in range(1, 6)]),
            'content_delivery': forms.RadioSelect(choices=[(i, str(i)) for i in range(1, 6)]),
            'support_approachability': forms.RadioSelect(choices=[(i, str(i)) for i in range(1, 6)]),
            'class_management': forms.RadioSelect(choices=[(i, str(i)) for i in range(1, 6)]),
            'communication_skills': forms.RadioSelect(choices=[(i, str(i)) for i in range(1, 6)]),
            'comments': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Additional comments...'}),
        }
class StudentUpdateForm(StudentRegistrationForm):
    """Update form with optional unit assignment capability."""
    assign_units_semester = forms.IntegerField(required=False, min_value=1, max_value=6)
    selected_units = forms.ModelMultipleChoiceField(
        queryset=Unit.objects.all(), required=False, help_text="Select units to register for the chosen semester"
    )

    def __init__(self, *args, **kwargs):
        course_initial = kwargs.pop('course_initial', None)
        super().__init__(*args, **kwargs)
        # Restrict selectable units to those belonging to the selected course if available
        try:
            if self.is_bound:
                course_pk = self.data.get('course')
                course_obj = None
                if course_pk:
                    course_obj = Course.objects.filter(Q(pk=course_pk) | Q(course_code=course_pk)).first()
                if not course_obj and self.instance and getattr(self.instance, 'course', None):
                    course_obj = self.instance.course
                if course_obj:
                    self.fields['selected_units'].queryset = Unit.objects.filter(courseunit__course=course_obj).distinct()
            elif course_initial:
                self.fields['selected_units'].queryset = Unit.objects.filter(courseunit__course=course_initial)
        except Exception:
            pass

    def clean(self):
        cleaned = super().clean()
        assign_units_semester = cleaned.get('assign_units_semester')
        selected_units = cleaned.get('selected_units')
        course = cleaned.get('course')
        # Validate selected units belong to the chosen course
        if selected_units and course:
            valid_unit_codes = set(CourseUnit.objects.filter(course=course).values_list('unit__unit_code', flat=True))
            for unit in selected_units:
                if unit.unit_code not in valid_unit_codes:
                    self.add_error('selected_units', f"Unit {unit.unit_code} is not part of course {course.course_code}")
        # If units provided, semester must be provided
        if selected_units and not assign_units_semester:
            self.add_error('assign_units_semester', 'Please provide the semester for unit assignment')
        return cleaned

    def save(self, commit=True):
        student = super().save(commit=commit)
        # Optionally create RegisteredUnits
        selected_units = self.cleaned_data.get('selected_units')
        assign_units_semester = self.cleaned_data.get('assign_units_semester')
        if student and selected_units and assign_units_semester:
            for unit in selected_units:
                RegisteredUnits.objects.get_or_create(
                    student=student,
                    unit_code=unit.unit_code,
                    semester=assign_units_semester
                )
        return student


class ReportsFilterForm(forms.Form):
    """Filters for generating receptionist reports."""
    course = forms.ModelChoiceField(queryset=Course.objects.all(), required=False)
    semester = forms.IntegerField(required=False, min_value=1, max_value=6)
    # Removed study_session filter in favor of current_semester
    unit = forms.ModelChoiceField(queryset=Unit.objects.all(), required=False, help_text="Filter students whose course includes this unit")
    admission_date_from = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    admission_date_to = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))

    def filter_queryset(self):
        """Return filtered queryset of students based on provided filters.
        Note: Admission date is approximated using next_semester_registration_date due to model constraints.
        """
        qs = Student.objects.select_related('course').all()
        course = self.cleaned_data.get('course')
        semester = self.cleaned_data.get('semester')
        study_session = self.cleaned_data.get('study_session')
        unit = self.cleaned_data.get('unit')
        date_from = self.cleaned_data.get('admission_date_from')
        date_to = self.cleaned_data.get('admission_date_to')

        if course:
            qs = qs.filter(course=course)
        if semester:
            qs = qs.filter(current_semester=semester)
        if study_session:
            # empty string means All
            if study_session != '':
                qs = qs.filter(study_session=study_session)
        if unit:
            qs = qs.filter(course__courseunit__unit=unit).distinct()
        # Filter by student registration date if provided
        if date_from:
            qs = qs.filter(registration_date__gte=date_from)
        if date_to:
            qs = qs.filter(registration_date__lte=date_to)
        return qs.distinct()

class TeacherStudentFilterForm(forms.Form):
    """Form for filtering students in teacher dashboard."""
    unit = forms.ModelChoiceField(
        queryset=Unit.objects.none(), 
        required=False, 
        empty_label="Select Unit",
        help_text="Filter by unit (only shows your assigned units)"
    )
    course = forms.ModelChoiceField(
        queryset=Course.objects.all(), 
        required=False, 
        empty_label="Select Course",
        help_text="Filter by course/class"
    )
    semester = forms.IntegerField(
        required=False, 
        min_value=1, 
        max_value=6,
        widget=forms.NumberInput(attrs={'placeholder': 'Semester (1-6)'}),
        help_text="Filter by semester"
    )
    
    def __init__(self, teacher=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if teacher:
            # Only show units assigned to this teacher
            assigned_units = teacher.get_active_assignments().values_list('unit', flat=True)
            self.fields['unit'].queryset = Unit.objects.filter(unit_code__in=assigned_units)
    
    def clean(self):
        cleaned_data = super().clean()
        unit = cleaned_data.get('unit')
        course = cleaned_data.get('course')
        semester = cleaned_data.get('semester')
        
        # At least one field must be provided
        if not any([unit, course, semester]):
            raise forms.ValidationError("Please select at least one filter criteria (unit, course, or semester).")
        
        return cleaned_data
    
    def filter_queryset(self, teacher=None):
        """Return filtered queryset of students based on provided filters."""
        qs = Student.objects.select_related('course').all()
        
        unit = self.cleaned_data.get('unit')
        course = self.cleaned_data.get('course')
        semester = self.cleaned_data.get('semester')
        
        # Apply course filter first (most general filter)
        if course:
            qs = qs.filter(course=course)
        
        # Apply unit filter
        if unit:
            # Verify teacher is assigned to this unit
            if teacher:
                teacher_assignment = TeacherUnitAssignment.objects.filter(
                    teacher=teacher,
                    unit=unit,
                    is_active=True
                ).first()
                if not teacher_assignment:
                    return Student.objects.none()  # Return empty queryset if not assigned
            
            # Filter students whose course includes this unit
            # Only use units from the database (course-unit relationships), not registered_units
            qs = qs.filter(course__courseunit__unit=unit).distinct()
        
        # Apply semester filter
        if semester:
            # First try registered_units, then fall back to current_semester
            students_with_registered_semester = qs.filter(registered_units__semester=semester)
            students_with_current_semester = qs.filter(current_semester=semester)
            
            # Combine both approaches
            qs = (students_with_registered_semester | students_with_current_semester).distinct()
        
        return qs.distinct().order_by('student_name')


# Club Forms
class ClubForm(forms.ModelForm):
    """Form for creating and editing clubs"""
    
    class Meta:
        model = Club
        fields = ['name', 'description', 'logo', 'patron', 'is_active']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Describe the club\'s purpose and activities...'}),
            'name': forms.TextInput(attrs={'placeholder': 'Enter club name'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Sort teachers by name for easier selection
        self.fields['patron'].queryset = Teacher.objects.filter(is_active=True).order_by('teacher_name')


class ClubJoinRequestForm(forms.ModelForm):
    """Form for students to request joining a club"""
    
    class Meta:
        model = ClubJoinRequest
        fields = ['club', 'interest_reason']
        widgets = {
            'interest_reason': forms.Textarea(attrs={
                'rows': 4, 
                'placeholder': 'Explain why you want to join this club and what you can contribute...'
            }),
            'club': forms.Select(attrs={'class': 'form-control'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show active clubs that are accepting new members
        self.fields['club'].queryset = Club.objects.filter(is_active=True).order_by('name')
        self.fields['club'].empty_label = "Select a club to join"
    
    def clean(self):
        cleaned_data = super().clean()
        club = cleaned_data.get('club')
        student = getattr(self, 'student', None)
        
        if club and student:
            # Check if student already has a pending or accepted request for this club
            existing_request = ClubJoinRequest.objects.filter(
                student=student, 
                club=club
            ).first()
            
            if existing_request:
                if existing_request.status == 'pending':
                    raise forms.ValidationError(f"You already have a pending request to join {club.name}.")
                elif existing_request.status == 'accepted':
                    raise forms.ValidationError(f"You are already a member of {club.name}.")
            
            # Check if student is already a member
            existing_membership = ClubMembership.objects.filter(
                student=student, 
                club=club, 
                is_active=True
            ).first()
            
            if existing_membership:
                raise forms.ValidationError(f"You are already a member of {club.name}.")
        
        return cleaned_data


class ClubRequestReviewForm(forms.ModelForm):
    """Form for teachers to review club join requests"""
    
    class Meta:
        model = ClubJoinRequest
        fields = ['status', 'review_notes']
        widgets = {
            'review_notes': forms.Textarea(attrs={
                'rows': 3, 
                'placeholder': 'Add any notes about your decision...'
            }),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show pending requests for review
        if self.instance and self.instance.status != 'pending':
            self.fields['status'].choices = [
                ('pending', 'Pending'),
                ('accepted', 'Accepted'),
                ('rejected', 'Rejected'),
            ]


