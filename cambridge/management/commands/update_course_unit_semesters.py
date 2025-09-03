from django.core.management.base import BaseCommand
from cambridge.models import CourseUnit

class Command(BaseCommand):
    help = 'Update course units with semester information for better display'

    def handle(self, *args, **options):
        self.stdout.write('Updating course units with semester information...')
        
        # Get all course units without semester information
        course_units = CourseUnit.objects.filter(semester_offered='')
        updated_count = 0
        
        for course_unit in course_units:
            # Assign semester based on unit code or other logic
            # This is a simple example - you can customize this logic
            unit_code = course_unit.unit.unit_code
            
            # Simple logic: assign semester based on unit code patterns
            if unit_code.startswith('CS'):
                semester = 'Semester 1'
            elif unit_code.startswith('IT'):
                semester = 'Semester 2'
            elif unit_code.startswith('DB'):
                semester = 'Semester 3'
            elif unit_code.startswith('WEB'):
                semester = 'Semester 4'
            else:
                # Default to semester 1 for unknown patterns
                semester = 'Semester 1'
            
            course_unit.semester_offered = semester
            course_unit.save()
            updated_count += 1
            
            self.stdout.write(f'Updated {course_unit.unit.unit_code} -> {semester}')
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully updated {updated_count} course units with semester information')
        )
        
        # Show summary
        total_units = CourseUnit.objects.count()
        units_with_semester = CourseUnit.objects.exclude(semester_offered='').count()
        
        self.stdout.write(f'Total course units: {total_units}')
        self.stdout.write(f'Units with semester info: {units_with_semester}')
        self.stdout.write(f'Units without semester info: {total_units - units_with_semester}') 