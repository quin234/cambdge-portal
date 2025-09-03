from django.core.management.base import BaseCommand
from cambridge.models import Course, Student
import csv
import os
from datetime import datetime

class Command(BaseCommand):
    help = 'Import students from CSV file to database'

    def add_arguments(self, parser):
        parser.add_argument('csv_file', type=str, help='Path to the CSV file')
        parser.add_argument('--skip-existing', action='store_true', help='Skip existing students')

    def handle(self, *args, **options):
        csv_file = options['csv_file']
        skip_existing = options['skip_existing']

        if not os.path.exists(csv_file):
            self.stdout.write(
                self.style.ERROR(f'CSV file not found: {csv_file}')
            )
            return

        # Course mapping - map CSV course codes to course names
        course_mapping = {
            'ACPE': 'Accounting and CPA',
            'DPE': 'Diploma in Public Relations',
            'CAE': 'Certificate in Accounting',
            'DHRI': 'Diploma in Human Resource Management',
            'DCS': 'Diploma in Computer Science',
            'DEEE': 'Diploma in Electrical Engineering',
            'CCHD': 'Certificate in Community Health Development',
            'CA': 'Certificate in Accounting',
            'DCHD': 'Diploma in Community Health Development',
            'DTM': 'Diploma in Tourism Management',
            'DAE': 'Diploma in Accounting',
            'DBC': 'Diploma in Business Computing',
            'CBM': 'Certificate in Business Management',
            'DBM': 'Diploma in Business Management',
            'DPA': 'Diploma in Public Administration',
            'CEEE': 'Certificate in Electrical Engineering',
            'ACFB': 'Artisan Certificate in Food and Beverage',
            'CFB': 'Certificate in Food and Beverage',
            'DFB': 'Diploma in Food and Beverage',
            'ENG': 'Engineering',
            'CBC': 'Certificate in Business Computing',
            'CJMC': 'Certificate in Journalism and Mass Communication',
            'CCO': 'Certificate in Community Development',
            'CND': 'Certificate in Nutrition and Dietetics',
            'DHRI': 'Diploma in Human Resource Management',
            'DID': 'Diploma in Interior Design',
            'CICT': 'Certificate in Information Communication Technology',
            'CCPE': 'Certificate in Computer Programming',
            'CPV': 'Certificate in Public Relations',
            'DJMC': 'Diploma in Journalism and Mass Communication',
            'DND': 'Diploma in Nutrition and Dietetics',
            'CSWCD': 'Certificate in Social Work and Community Development',
            'CTM': 'Certificate in Tourism Management',
            'CSS': 'Certificate in Secretarial Studies',
            'CCHD': 'Certificate in Community Health Development',
        }

        # Create courses if they don't exist
        courses = {}
        for course_code, course_name in course_mapping.items():
            course, created = Course.objects.get_or_create(
                course_code=course_code,
                defaults={'course_name': course_name}
            )
            courses[course_code] = course
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f'Created course: {course_name} ({course_code})')
                )

        # Read CSV file
        students_created = 0
        students_skipped = 0
        students_updated = 0

        with open(csv_file, 'r', encoding='utf-8') as file:
            csv_reader = csv.DictReader(file)
            
            for row in csv_reader:
                try:
                    # Extract data from CSV
                    admission_number = row['Admission Number'].strip()
                    first_name = row['First Name'].strip()
                    last_name = row['Last Name'].strip()
                    phone_number = row['Phone Number'].strip()
                    course_code = row['Course Code'].strip()
                    
                    # Combine first and last name
                    student_name = f"{first_name} {last_name}".strip()
                    
                    # Skip if no name
                    if not student_name:
                        self.stdout.write(
                            self.style.WARNING(f'Skipping row with no name: {admission_number}')
                        )
                        continue
                    
                    # Check if student already exists
                    existing_student = Student.objects.filter(studentID=admission_number).first()
                    
                    if existing_student and skip_existing:
                        students_skipped += 1
                        self.stdout.write(
                            self.style.WARNING(f'Skipped existing student: {student_name} ({admission_number})')
                        )
                        continue
                    
                    # Get course
                    course = courses.get(course_code)
                    if not course:
                        self.stdout.write(
                            self.style.WARNING(f'Unknown course code: {course_code} for student {admission_number}')
                        )
                        # Create a default course
                        course, created = Course.objects.get_or_create(
                            course_code=course_code,
                            defaults={'course_name': f'Course {course_code}'}
                        )
                        courses[course_code] = course
                    
                    # Prepare student data
                    student_data = {
                        'studentID': admission_number,
                        'student_name': student_name,
                        'student_contact': phone_number,
                        'course': course,
                        'county': 'Nairobi',  # Default county since not in CSV
                        'duration': 3,  # Default duration since not in CSV
                        'study_session': 'Full Time',  # Default session since not in CSV
                        'password': 'password123',  # Default password
                    }
                    
                    if existing_student:
                        # Update existing student
                        for field, value in student_data.items():
                            if field != 'studentID':  # Don't update the ID
                                setattr(existing_student, field, value)
                        existing_student.save()
                        students_updated += 1
                        self.stdout.write(
                            self.style.SUCCESS(f'Updated student: {student_name} ({admission_number})')
                        )
                    else:
                        # Create new student
                        Student.objects.create(**student_data)
                        students_created += 1
                        self.stdout.write(
                            self.style.SUCCESS(f'Created student: {student_name} ({admission_number})')
                        )
                
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error processing row: {row} - {str(e)}')
                    )

        # Summary
        self.stdout.write('\n' + '=' * 50)
        self.stdout.write('IMPORT SUMMARY')
        self.stdout.write('=' * 50)
        self.stdout.write(f'Students created: {students_created}')
        self.stdout.write(f'Students updated: {students_updated}')
        self.stdout.write(f'Students skipped: {students_skipped}')
        self.stdout.write(f'Total students in database: {Student.objects.count()}')
        
        # Show sample of imported students
        self.stdout.write('\nSample of imported students:')
        for student in Student.objects.all()[:10]:
            self.stdout.write(f'  - {student.student_name} ({student.studentID}) - {student.course.course_name}') 