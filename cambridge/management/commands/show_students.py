from django.core.management.base import BaseCommand
from cambridge.models import Student, Course, Result

class Command(BaseCommand):
    help = 'Show all students in the database'

    def handle(self, *args, **options):
        students = Student.objects.all()
        
        if not students.exists():
            self.stdout.write(self.style.WARNING('No students found in the database.'))
            return
        
        self.stdout.write(self.style.SUCCESS(f'Found {students.count()} student(s):'))
        self.stdout.write('=' * 80)
        
        for student in students:
            self.stdout.write(f'ID: {student.id}')
            self.stdout.write(f'Student ID: {student.studentID}')
            self.stdout.write(f'Name: {student.student_name}')
            self.stdout.write(f'Contact: {student.student_contact}')
            self.stdout.write(f'Course: {student.course.course_name} ({student.course.course_code})')
            self.stdout.write(f'County: {student.county}')
            self.stdout.write(f'Duration: {student.duration}')
            self.stdout.write(f'Current Semester: {student.study_session}')
            
            # Count results for this student
            result_count = Result.objects.filter(studentID=student).count()
            self.stdout.write(f'Results: {result_count}')
            
            self.stdout.write('-' * 40)
        
        # Also show courses
        courses = Course.objects.all()
        self.stdout.write(self.style.SUCCESS(f'\nFound {courses.count()} course(s):'))
        for course in courses:
            self.stdout.write(f'- {course.course_name} ({course.course_code})') 