from django.db import models
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password
from django.core.validators import FileExtensionValidator
from django.utils import timezone

# Create your models here.
from django.conf import settings
from django.db import models

class LecturerEvaluation(models.Model):
    student = models.ForeignKey('Student', on_delete=models.CASCADE, related_name='evaluations')
    lecturer = models.ForeignKey('Teacher', on_delete=models.CASCADE, related_name='evaluations')
    dressing_code = models.PositiveSmallIntegerField(choices=[(i, str(i)) for i in range(1, 6)])
    content_delivery = models.PositiveSmallIntegerField(choices=[(i, str(i)) for i in range(1, 6)])
    support_approachability = models.PositiveSmallIntegerField(choices=[(i, str(i)) for i in range(1, 6)])
    class_management = models.PositiveSmallIntegerField(choices=[(i, str(i)) for i in range(1, 6)])
    communication_skills = models.PositiveSmallIntegerField(choices=[(i, str(i)) for i in range(1, 6)])
    comments = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'lecturer')
        verbose_name = 'Lecturer Evaluation'
        verbose_name_plural = 'Lecturer Evaluations'

    def __str__(self):
        return f"Evaluation by {self.student} for {self.lecturer}"

class Teacher(models.Model):
    teacher_id = models.CharField(max_length=20, unique=True, db_index=True)
    teacher_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15)
    department = models.CharField(max_length=100)
    password = models.CharField(max_length=100, default='123456')  # Plain text password field
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Add many-to-many relationship with units for easier admin management
    units = models.ManyToManyField('Unit', through='TeacherUnitAssignment', blank=True, related_name='teachers')

    def __str__(self):
        return f"{self.teacher_name} ({self.teacher_id})"
    
    def get_active_assignments(self, semester=None):
        """Get active unit assignments for this teacher"""
        queryset = self.teacherunitassignment_set.filter(is_active=True)
        if semester:
            queryset = queryset.filter(semester=semester)
        return queryset.select_related('unit')
    
    def sync_units_to_assignments(self, semester="Semester 1"):
        """Sync units from ManyToManyField to TeacherUnitAssignment records"""
        created_count = 0
        for unit in self.units.all():
            assignment, created = TeacherUnitAssignment.objects.get_or_create(
                teacher=self,
                unit=unit,
                defaults={
                    'semester': semester,
                    'is_active': True
                }
            )
            if created:
                created_count += 1
        return created_count

    class Meta:
        db_table = 'cambridge_teacher'
        verbose_name = 'Teacher'
        verbose_name_plural = 'Teachers'

class TeacherUnitAssignment(models.Model):
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, db_index=True)
    unit = models.ForeignKey('Unit', on_delete=models.CASCADE, to_field='unit_code', db_index=True)
    semester = models.CharField(max_length=20)
    is_active = models.BooleanField(default=True)
    assigned_date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.teacher.teacher_name} - {self.unit.unit_name} ({self.semester})"

    class Meta:
        unique_together = ['teacher', 'unit', 'semester']
        db_table = 'cambridge_teacherunitassignment'
        verbose_name = 'Teacher Unit Assignment'
        verbose_name_plural = 'Teacher Unit Assignments'

class Course(models.Model):
    course_code = models.CharField(max_length=20, unique=True, db_index=True)
    course_name = models.CharField(max_length=100)
    # Add many-to-many relationship with units for easier admin management
    units = models.ManyToManyField('Unit', through='CourseUnit', blank=True, related_name='courses')

    def __str__(self):
        return self.course_name
    
    def get_core_units_count(self):
        return self.courseunit_set.filter(is_core=True).count()
    
    def get_elective_units_count(self):
        return self.courseunit_set.filter(is_core=False).count()
    
    def get_total_units_count(self):
        return self.courseunit_set.count()
    
    def get_enrolled_students_count(self):
        return self.student_set.count()

    class Meta:
        db_table = 'cambridge_course'
        verbose_name = 'Course'
        verbose_name_plural = 'Courses'

class CourseUnit(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, db_index=True)
    unit = models.ForeignKey('Unit', on_delete=models.CASCADE, to_field='unit_code', db_index=True)
    is_core = models.BooleanField(default=True, help_text="Whether this is a core unit for the course")
    semester_offered = models.CharField(max_length=20, blank=True, help_text="Semester when this unit is offered")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.course.course_name} - {self.unit.unit_name}"

    class Meta:
        unique_together = ['course', 'unit']
        db_table = 'cambridge_courseunit'
        verbose_name = 'Course Unit'
        verbose_name_plural = 'Course Units'

class Student(models.Model):
    studentID = models.CharField(max_length=20, unique=True, db_index=True)
    student_name = models.CharField(max_length=100)
    student_contact = models.CharField(max_length=15)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, to_field='course_code', db_index=True)
    county = models.CharField(max_length=50)
    duration = models.IntegerField()
    parent_guardian = models.CharField(max_length=100, null=True, blank=True, help_text="Parent or Guardian Name")
    admission_type = models.CharField(
        max_length=30,
        choices=[
            ('Diploma', 'Diploma'),
            ('Certificate', 'Certificate'),
            ('Artisan', 'Artisan'),
            ('InuaJamii', 'InuaJamii'),
        ],
        default='InuaJamii',
        null=True,
        blank=True,
        help_text="Type of admission"
    )
    gender = models.CharField(max_length=6, choices=[('Male', 'Male'), ('Female', 'Female')], default='Male', null=True, blank=True, help_text="Gender")
    current_semester = models.IntegerField(
        choices=[(i, f'Semester {i}') for i in range(1, 7)],
        default=1,
        help_text="Current academic semester (1-6)"
    )
    
    password = models.CharField(max_length=100, default='123456')  # Plain text password field
    has_registered_next_semester = models.BooleanField(default=False, help_text="Whether student has registered for next semester")
    next_semester_registration_date = models.DateTimeField(null=True, blank=True, help_text="Date when student registered for next semester")
    registration_date = models.DateField(auto_now_add=True, help_text="Date the student record was created/registered")
    status = models.CharField(
        max_length=20,
        choices=[
            ('Active', 'Active'),
            ('Graduated', 'Graduated'),
            ('Deferred', 'Deferred'),
            ('Expelled', 'Expelled')
        ],
        default='Active'
    )

    def __str__(self):
        return f"{self.student_name} ({self.studentID})"
    
    def get_active_club_memberships(self):
        """Get all active club memberships for this student"""
        return self.club_memberships.filter(is_active=True).select_related('club')
    
    def get_club_membership_count(self):
        """Get the number of active club memberships for this student"""
        return self.club_memberships.filter(is_active=True).count()
    
    def is_member_of_club(self, club):
        """Check if this student is an active member of a specific club"""
        return self.club_memberships.filter(club=club, is_active=True).exists()
    
    def get_pending_club_requests(self):
        """Get all pending club join requests for this student"""
        return self.club_requests.filter(status='pending').select_related('club')

    class Meta:
        ordering = ['student_name']
        db_table = 'cambridge_student'
        verbose_name = 'Student'
        verbose_name_plural = 'Students'

class Unit(models.Model):
    unit_code = models.CharField(max_length=20, primary_key=True)
    unit_name = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.unit_code} - {self.unit_name}"

    class Meta:
        db_table = 'cambridge_unit'
        verbose_name = 'Unit'
        verbose_name_plural = 'Units'

class Result(models.Model):
    studentID = models.ForeignKey(Student, on_delete=models.CASCADE, db_index=True)
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, to_field='unit_code', db_index=True)
    semester = models.CharField(max_length=20)
    total_marks = models.IntegerField()
    grade = models.CharField(max_length=10)

    def __str__(self):
        return f"{self.studentID} - {self.unit} - {self.semester} - {self.grade}"

    class Meta:
        db_table = 'cambridge_result'
        verbose_name = 'Result'
        verbose_name_plural = 'Results'
        unique_together = ['studentID', 'unit', 'semester']

class Fee(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, db_index=True)
    AdmNumber = models.CharField(max_length=20, db_index=True, null=True, blank=True)
    fee_balance = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    term = models.CharField(max_length=20)  # e.g., "Term 2 - 2025"
    amount_due = models.DecimalField(max_digits=10, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    due_date = models.DateField()
    is_paid = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.student.student_name} - {self.term}"

    @property
    def balance(self):
        return self.amount_due - self.amount_paid

    @property
    def payment_status(self):
        if self.amount_paid >= self.amount_due:
            return "Paid"
        elif self.amount_paid > 0:
            return "Partial"
        else:
            return "Unpaid"

    class Meta:
        unique_together = ['student', 'term']
        db_table = 'cambridge_fee'
        verbose_name = 'Fee'
        verbose_name_plural = 'Fees'

# Balances model removed — fee balances are now stored on the Fee model (AdmNumber, balance fields)
class HostelBooking(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, db_index=True)
    term = models.CharField(max_length=20)  # e.g., "Term 2 - 2025"
    is_booked = models.BooleanField(default=False)
    booking_date = models.DateTimeField(null=True, blank=True)
    room_type = models.CharField(max_length=50, default="Shared Room")
    hostel_fee = models.DecimalField(max_digits=10, decimal_places=2, default=25000)
    confirmation_policy_accepted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.student.student_name} - {self.term}"

    class Meta:
        unique_together = ['student', 'term']
        db_table = 'cambridge_hostelbooking'
        verbose_name = 'Hostel Booking'
        verbose_name_plural = 'Hostel Bookings'


class RegisteredUnits(models.Model):
    """Model to track student unit registrations"""
    student = models.ForeignKey(Student, on_delete=models.CASCADE, db_index=True, related_name='registered_units')
    unit_code = models.CharField(max_length=20, db_index=True)
    semester = models.IntegerField(help_text="Current semester (1-6)")
    registration_date = models.DateTimeField(auto_now_add=True)
    is_checked = models.BooleanField(default=False, help_text="True if results have been entered for this registration.")
    
    def __str__(self):
        return f"{self.student.student_name} - {self.unit_code} (Semester {self.semester})"
    
    @property
    def unit(self):
        """Get the unit object"""
        from .models import Unit
        return Unit.objects.get(unit_code=self.unit_code)
    
    class Meta:
        unique_together = ['student', 'unit_code', 'semester']
        db_table = 'cambridge_registeredunits'
        verbose_name = 'Registered Unit'
        verbose_name_plural = 'Registered Units'
        ordering = ['student', 'semester', 'unit_code']

class Club(models.Model):
    """Model to store all clubs available in the school"""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField()
    logo = models.ImageField(upload_to='club_logos/', blank=True, null=True)
    patron = models.ForeignKey('Teacher', on_delete=models.SET_NULL, null=True, blank=True, help_text="Club patron/teacher in charge")
    is_active = models.BooleanField(default=True, help_text="Whether the club is currently accepting new members")
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    def __str__(self):
        return self.name
    
    def get_members_count(self):
        """Get the number of active members in this club"""
        return self.clubmembership_set.filter(is_active=True).count()
    
    def get_pending_requests_count(self):
        """Get the number of pending join requests for this club"""
        return self.clubjoinrequest_set.filter(status='pending').count()
    
    def get_active_members(self):
        """Get all active members of this club"""
        return self.clubmembership_set.filter(is_active=True).select_related('student')
    
    def is_student_member(self, student):
        """Check if a specific student is an active member of this club"""
        return self.clubmembership_set.filter(student=student, is_active=True).exists()

    class Meta:
        db_table = 'cambridge_club'
        verbose_name = 'Club'
        verbose_name_plural = 'Clubs'
        ordering = ['name']


class ClubJoinRequest(models.Model):
    """Model to store student requests to join a club"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
    ]
    
    student = models.ForeignKey('Student', on_delete=models.CASCADE, related_name='club_requests')
    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name='clubjoinrequest_set')
    interest_reason = models.TextField(help_text="Why the student wants to join this club")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey('Teacher', on_delete=models.SET_NULL, null=True, blank=True, help_text="Teacher who reviewed the request")
    review_notes = models.TextField(blank=True, help_text="Notes from the reviewer")

    def __str__(self):
        return f'{self.student} - {self.club} ({self.status})'
    
    def save(self, *args, **kwargs):
        """Override save to automatically create ClubMembership when status is accepted"""
        is_new = self.pk is None
        old_status = None
        
        if not is_new:
            try:
                old_instance = ClubJoinRequest.objects.get(pk=self.pk)
                old_status = old_instance.status
            except ClubJoinRequest.DoesNotExist:
                pass
        
        super().save(*args, **kwargs)
        
        # If status changed to 'accepted', create ClubMembership record
        if self.status == 'accepted' and (is_new or old_status != 'accepted'):
            ClubMembership.objects.get_or_create(
                student=self.student,
                club=self.club,
                defaults={
                    'join_request': self,
                    'joined_at': timezone.now()
                }
            )
    
    class Meta:
        unique_together = ('student', 'club')
        db_table = 'cambridge_clubjoinrequest'
        verbose_name = 'Club Join Request'
        verbose_name_plural = 'Club Join Requests'
        ordering = ['-created_at']


class ClubMembership(models.Model):
    """Model to store students who are enrolled in a club"""
    student = models.ForeignKey('Student', on_delete=models.CASCADE, related_name='club_memberships')
    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name='clubmembership_set')
    join_request = models.OneToOneField(ClubJoinRequest, on_delete=models.SET_NULL, null=True, blank=True, help_text="The original join request that led to this membership")
    joined_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True, help_text="Whether the membership is currently active")
    left_at = models.DateTimeField(null=True, blank=True, help_text="When the student left the club")
    
    def __str__(self):
        status = "Active" if self.is_active else "Inactive"
        return f'{self.student} - {self.club} ({status})'
    
    def leave_club(self):
        """Mark the student as having left the club"""
        self.is_active = False
        self.left_at = timezone.now()
        self.save()
    
    class Meta:
        unique_together = ('student', 'club')
        db_table = 'cambridge_clubmembership'
        verbose_name = 'Club Membership'
        verbose_name_plural = 'Club Memberships'
        ordering = ['-joined_at']

class SystemSettings(models.Model):
    """Global system settings for controlling features"""
    nominal_roll_signing_enabled = models.BooleanField(default=False, help_text="Enable nominal roll signing for students")
    max_semester_limit = models.IntegerField(default=6, help_text="Maximum semester limit for students")
    teacher_self_assignment_enabled = models.BooleanField(default=False, help_text="Enable teachers to self-assign units")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"System Settings (Updated: {self.updated_at.strftime('%Y-%m-%d %H:%M')})"

    class Meta:
        db_table = 'cambridge_systemsettings'
        verbose_name = 'System Settings'
        verbose_name_plural = 'System Settings'

    @classmethod
    def get_settings(cls):
        """Get or create system settings"""
        settings, created = cls.objects.get_or_create(pk=1)
        return settings


class TeacherAttendance(models.Model):
    """Model to track teacher login and logout sessions"""
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, db_index=True)
    login_time = models.DateTimeField(auto_now_add=True, help_text="Date and time when teacher logged in")
    logout_time = models.DateTimeField(null=True, blank=True, help_text="Date and time when teacher logged out")
    attendance_date = models.DateField(auto_now_add=True, help_text="Date of attendance (for unique constraint)")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        if self.logout_time:
            return f"{self.teacher.teacher_name} - {self.login_time.strftime('%Y-%m-%d %H:%M')} to {self.logout_time.strftime('%H:%M')}"
        else:
            return f"{self.teacher.teacher_name} - {self.login_time.strftime('%Y-%m-%d %H:%M')} (Currently signed in)"

    @property
    def is_currently_signed_in(self):
        """Check if teacher is currently signed in (has login but no logout)"""
        return self.logout_time is None

    @property
    def session_duration(self):
        """Calculate session duration if logged out"""
        if self.logout_time:
            return self.logout_time - self.login_time
        return None

    class Meta:
        db_table = 'cambridge_teacherattendance'
        verbose_name = 'Teacher Attendance'
        verbose_name_plural = 'Teacher Attendances'
        ordering = ['-login_time']  # Most recent login at the top
    
    def clean(self):
        """Custom validation to prevent multiple sign-ins per day"""
        from django.core.exceptions import ValidationError
        from datetime import date
        
        # Set the attendance_date to today's date for new records
        if self.pk is None:  # Only for new records
            self.attendance_date = date.today()
        
        if self.pk is None:  # Only check for new records
            # Check if teacher already has an attendance record for the same day
            same_day_records = TeacherAttendance.objects.filter(
                teacher=self.teacher,
                attendance_date=self.attendance_date
            )
            if same_day_records.exists():
                raise ValidationError(
                    f'Teacher {self.teacher.teacher_name} already has an attendance record for {self.attendance_date}. Only one sign-in per day is allowed.'
                )
    
    def save(self, *args, **kwargs):
        """Override save to include validation"""
        self.clean()
        super().save(*args, **kwargs)
    
    class Meta:
        db_table = 'cambridge_teacherattendance'
        verbose_name = 'Teacher Attendance'
        verbose_name_plural = 'Teacher Attendances'
        ordering = ['-login_time']  # Most recent login at the top
        unique_together = ['teacher', 'attendance_date']  # One attendance record per teacher per day




class StudentRegistration(models.Model):
    """Lightweight table to capture new student registration intents from landing page."""
    full_name = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=20, blank=True)
    gender = models.CharField(max_length=10)
    location = models.CharField(max_length=100)
    course = models.CharField(max_length=100)
    kcse_grade = models.CharField(max_length=10, blank=True, default='None')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'students_registration'
        ordering = ['-created_at']
        verbose_name = 'Student Registration'
        verbose_name_plural = 'Student Registrations'

    def __str__(self):
        return f"{self.full_name} - {self.course}"
