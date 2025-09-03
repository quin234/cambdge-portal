from django.core.management.base import BaseCommand
from cambridge.models import Student, Course

class Command(BaseCommand):
    help = 'Creates test student accounts'

    def handle(self, *args, **options):
        # Get existing courses
        courses = Course.objects.all()
        if not courses.exists():
            self.stdout.write(self.style.ERROR('No courses found. Please add courses first.'))
            return
        
        # Create test students with different courses
        test_students = [
            {
                'studentID': 'STU001/2024',
                'student_name': 'John Doe',
                'student_contact': '0712345678',
                'course_code': 'CICT',
                'county': 'Nairobi',
                'duration': 2,
                'study_session': 'Morning',
                'password': 'password123'
            },
            {
                'studentID': 'STU002/2024',
                'student_name': 'Jane Smith',
                'student_contact': '0723456789',
                'course_code': 'CBM',
                'county': 'Mombasa',
                'duration': 3,
                'study_session': 'Evening',
                'password': 'password456'
            },
            {
                'studentID': 'STU003/2024',
                'student_name': 'Mike Johnson',
                'student_contact': '0734567890',
                'course_code': 'CBF',
                'county': 'Kisumu',
                'duration': 2,
                'study_session': 'Morning',
                'password': 'password789'
            },
            {
                'studentID': 'STU004/2024',
                'student_name': 'Sarah Wilson',
                'student_contact': '0745678901',
                'course_code': 'CICT',
                'county': 'Nakuru',
                'duration': 3,
                'study_session': 'Evening',
                'password': 'password101'
            },
            {
                'studentID': 'STU005/2024',
                'student_name': 'David Brown',
                'student_contact': '0756789012',
                'course_code': 'CBM',
                'county': 'Eldoret',
                'duration': 2,
                'study_session': 'Morning',
                'password': 'password202'
            }
        ]
        
        created_count = 0
        for student_data in test_students:
            try:
                course = Course.objects.get(course_code=student_data['course_code'])
                
                # Check if student already exists
                if not Student.objects.filter(studentID=student_data['studentID']).exists():
                    student = Student.objects.create(
                        studentID=student_data['studentID'],
                        student_name=student_data['student_name'],
                        student_contact=student_data['student_contact'],
                        course=course,
                        county=student_data['county'],
                        duration=student_data['duration'],
                        study_session=student_data['study_session'],
                        password=student_data['password']
                    )
                    created_count += 1
                    
                    self.stdout.write(f"Created: {student.student_name} ({student.studentID})")
                    self.stdout.write(f"  Course: {course.course_name}")
                    self.stdout.write(f"  Password: {student.password}")
                    self.stdout.write("")
                else:
                    self.stdout.write(f"Student {student_data['studentID']} already exists, skipping...")
                    
            except Course.DoesNotExist:
                self.stdout.write(self.style.WARNING(f"Course {student_data['course_code']} not found, skipping student {student_data['student_name']}"))
        
        self.stdout.write(self.style.SUCCESS(f'Successfully created {created_count} test students!'))
        self.stdout.write("You can now login using any of the student IDs and their corresponding passwords.") 