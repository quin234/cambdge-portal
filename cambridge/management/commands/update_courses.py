from django.core.management.base import BaseCommand
from cambridge.models import Course, Student
import csv

class Command(BaseCommand):
    help = 'Update courses with proper names from CSV data'

    def add_arguments(self, parser):
        parser.add_argument('csv_file', type=str, help='Path to the CSV file')
        parser.add_argument('--clear-existing', action='store_true', help='Clear all existing courses first')

    def handle(self, *args, **options):
        csv_file = options['csv_file']
        clear_existing = options['clear_existing']

        # Comprehensive course mapping based on actual course codes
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
            'DID': 'Diploma in Interior Design',
            'CICT': 'Certificate in Information Communication Technology',
            'CCPE': 'Certificate in Computer Programming',
            'CPV': 'Certificate in Public Relations',
            'DJMC': 'Diploma in Journalism and Mass Communication',
            'DND': 'Diploma in Nutrition and Dietetics',
            'CSWCD': 'Certificate in Social Work and Community Development',
            'CTM': 'Certificate in Tourism Management',
            'CSS': 'Certificate in Secretarial Studies',
            'DGA': 'Diploma in General Administration',
            'ACBT': 'Artisan Certificate in Business Technology',
            'CBF': 'Certificate in Business Finance',
            'DFD': 'Diploma in Food and Dietetics',
            'CPA': 'Certificate in Public Administration',
            'DA': 'Diploma in Accounting',
            'CCDA': 'Certificate in Community Development and Administration',
            'CHRI': 'Certificate in Human Resource Information',
            'DCO': 'Diploma in Community Development',
            'DSWCD': 'Diploma in Social Work and Community Development',
            'DCDA': 'Diploma in Community Development and Administration',
            'DC': 'Diploma in Computing',
            'CC': 'Certificate in Computing',
            'DCP': 'Diploma in Computer Programming',
            'CTGO': 'Certificate in Tourism and Government Operations',
            'ACEI': 'Artisan Certificate in Electrical Installation',
            'CFD': 'Certificate in Food and Dietetics',
            'CGA': 'Certificate in General Administration',
            'DHRM': 'Diploma in Human Resource Management',
            'CHRM': 'Certificate in Human Resource Management',
            'DICT': 'Diploma in Information Communication Technology',
            'DSS': 'Diploma in Secretarial Studies',
            'CWF': 'Certificate in Web Fundamentals',
            'DP': 'Diploma in Programming',
        }

        if clear_existing:
            # Clear all existing courses
            self.stdout.write("Clearing all existing courses...")
            Course.objects.all().delete()
            self.stdout.write(
                self.style.SUCCESS("All existing courses cleared!")
            )

        # Create courses from mapping
        courses_created = 0
        for course_code, course_name in course_mapping.items():
            course, created = Course.objects.get_or_create(
                course_code=course_code,
                defaults={'course_name': course_name}
            )
            if created:
                courses_created += 1
                self.stdout.write(
                    self.style.SUCCESS(f'Created course: {course_name} ({course_code})')
                )

        # Update existing courses with proper names
        courses_updated = 0
        for course_code, course_name in course_mapping.items():
            try:
                course = Course.objects.get(course_code=course_code)
                if course.course_name != course_name:
                    course.course_name = course_name
                    course.save()
                    courses_updated += 1
                    self.stdout.write(
                        self.style.SUCCESS(f'Updated course: {course_name} ({course_code})')
                    )
            except Course.DoesNotExist:
                pass

        # Summary
        self.stdout.write('\n' + '=' * 50)
        self.stdout.write('COURSE UPDATE SUMMARY')
        self.stdout.write('=' * 50)
        self.stdout.write(f'Courses created: {courses_created}')
        self.stdout.write(f'Courses updated: {courses_updated}')
        self.stdout.write(f'Total courses in database: {Course.objects.count()}')

        # Show all courses
        self.stdout.write('\nAll courses in database:')
        for course in Course.objects.all().order_by('course_code'):
            self.stdout.write(f'  - {course.course_code}: {course.course_name}')

        # Check for students with missing courses
        self.stdout.write('\nChecking for students with missing courses...')
        missing_courses = set()
        with open(csv_file, 'r', encoding='utf-8') as file:
            csv_reader = csv.DictReader(file)
            for row in csv_reader:
                course_code = row['Course Code'].strip()
                if course_code not in course_mapping:
                    missing_courses.add(course_code)

        if missing_courses:
            self.stdout.write(
                self.style.WARNING(f'Missing course mappings for: {", ".join(sorted(missing_courses))}')
            )
        else:
            self.stdout.write(
                self.style.SUCCESS('All course codes have proper mappings!')
            ) 