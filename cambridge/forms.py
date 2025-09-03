from django import forms
from django.contrib.auth.models import User, Group
from django.db.models import Q
from .models import Student, Course, Unit, CourseUnit, RegisteredUnits


class ReceptionistLoginForm(forms.Form):
    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput())


class StudentRegistrationForm(forms.ModelForm):
    """Form for receptionist to register a new student (no unit assignment)."""

    class Meta:
        model = Student
        fields = [
            'studentID', 'student_name', 'student_contact', 'course', 'county',
            'duration', 'study_session', 'current_semester', 'password'
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Sort course choices for easier selection
        self.fields['course'].queryset = Course.objects.all().order_by('course_name', 'course_code')

    def clean(self):
        cleaned = super().clean()
        return cleaned

    def save(self, commit=True):
        return super().save(commit=commit)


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


