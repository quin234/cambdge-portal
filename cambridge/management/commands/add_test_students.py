from django.core.management.base import BaseCommand
from cambridge.models import Course, Student
from django.contrib.auth.hashers import make_password

class Command(BaseCommand):
    help = 'Add 5 test students to the database'

    def handle(self, *args, **options):
        # First, create some courses if they don't exist
        courses_data = [
            {'course_code': 'CS101', 'course_name': 'Computer Science'},
            {'course_code': 'BS101', 'course_name': 'Business Administration'},
            {'course_code': 'ENG101', 'course_name': 'Engineering'},
            {'course_code': 'ART101', 'course_name': 'Arts and Design'},
            {'course_code': 'MED101', 'course_name': 'Medical Sciences'},
        ]

        courses = {}
        for course_data in courses_data:
            course, created = Course.objects.get_or_create(
                course_code=course_data['course_code'],
                defaults={'course_name': course_data['course_name']}
            )
            courses[course_data['course_code']] = course
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f'Created course: {course.course_name}')
                )

        # Test students data
        test_students = [
            {
                'studentID': 'STU001',
                'student_name': 'John Smith',
                'student_contact': '+254700123456',
                'course': courses['CS101'],
                'county': 'Nairobi',
                'duration': 4,
                'study_session': 'Full Time',
                'password': 'password123'
            },
            {
                'studentID': 'STU002',
                'student_name': 'Mary Johnson',
                'student_contact': '+254700234567',
                'course': courses['BS101'],
                'county': 'Mombasa',
                'duration': 3,
                'study_session': 'Part Time',
                'password': 'password123'
            },
            {
                'studentID': 'STU003',
                'student_name': 'David Wilson',
                'student_contact': '+254700345678',
                'course': courses['ENG101'],
                'county': 'Kisumu',
                'duration': 4,
                'study_session': 'Full Time',
                'password': 'password123'
            },
            {
                'studentID': 'STU004',
                'student_name': 'Sarah Brown',
                'student_contact': '+254700456789',
                'course': courses['ART101'],
                'county': 'Nakuru',
                'duration': 3,
                'study_session': 'Full Time',
                'password': 'password123'
            },
            {
                'studentID': 'STU005',
                'student_name': 'Michael Davis',
                'student_contact': '+254700567890',
                'course': courses['MED101'],
                'county': 'Eldoret',
                'duration': 5,
                'study_session': 'Full Time',
                'password': 'password123'
            }
        ]

        # Add students to database
        for student_data in test_students:
            student, created = Student.objects.get_or_create(
                studentID=student_data['studentID'],
                defaults={
                    'student_name': student_data['student_name'],
                    'student_contact': student_data['student_contact'],
                    'course': student_data['course'],
                    'county': student_data['county'],
                    'duration': student_data['duration'],
                    'study_session': student_data['study_session'],
                    'password': student_data['password']
                }
            )
            
            if created:
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Created student: {student.student_name} ({student.studentID})'
                    )
                )
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f'Student already exists: {student.student_name} ({student.studentID})'
                    )
                )

        self.stdout.write(
            self.style.SUCCESS('Successfully added test students to the database!')
        )
        
        # Display summary
        total_students = Student.objects.count()
        self.stdout.write(f'Total students in database: {total_students}')
        
        # Show all students
        self.stdout.write('\nAll students in database:')
        for student in Student.objects.all():
            self.stdout.write(
                f'- {student.student_name} ({student.studentID}) - {student.course.course_name}'
            ) 