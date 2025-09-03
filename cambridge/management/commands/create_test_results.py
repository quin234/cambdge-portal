from django.core.management.base import BaseCommand
from cambridge.models import Student, Unit, Result
import random

class Command(BaseCommand):
    help = 'Create sample academic results for testing'

    def handle(self, *args, **options):
        # Get some students
        students = Student.objects.all()[:10]  # Take first 10 students
        
        if not students.exists():
            self.stdout.write(self.style.ERROR('No students found in database.'))
            return
        
        # Create some sample units if they don't exist
        sample_units = [
            ('MATH101', 'Mathematics I'),
            ('ENG101', 'English I'),
            ('COMP101', 'Computer Science I'),
            ('BUS101', 'Business Management I'),
            ('SCI101', 'Science I'),
            ('HIST101', 'History I'),
            ('GEO101', 'Geography I'),
            ('LIT101', 'Literature I'),
        ]
        
        for unit_code, unit_name in sample_units:
            unit, created = Unit.objects.get_or_create(
                unit_code=unit_code,
                defaults={'unit_name': unit_name}
            )
            if created:
                self.stdout.write(f'Created unit: {unit_code} - {unit_name}')
        
        # Sample semesters
        semesters = ['2023-1', '2023-2', '2024-1', '2024-2']
        
        # Sample grades
        grades = ['A', 'B', 'C', 'D', 'F']
        
        results_created = 0
        
        for student in students:
            # Create 2-4 results per student
            num_results = random.randint(2, 4)
            student_units = random.sample(list(Unit.objects.all()), num_results)
            
            for unit in student_units:
                semester = random.choice(semesters)
                total_marks = random.randint(40, 100)
                grade = random.choice(grades)
                
                # Check if result already exists
                if not Result.objects.filter(studentID=student, unit=unit, semester=semester).exists():
                    result = Result.objects.create(
                        studentID=student,
                        unit=unit,
                        semester=semester,
                        total_marks=total_marks,
                        grade=grade
                    )
                    results_created += 1
                    self.stdout.write(f'Created result: {student.student_name} - {unit.unit_code} - {semester} - {grade}')
        
        self.stdout.write(self.style.SUCCESS(f'Successfully created {results_created} academic results.'))
        self.stdout.write('You can now test the dashboard with a student login.') 