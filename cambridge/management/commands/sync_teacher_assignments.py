from django.core.management.base import BaseCommand
from cambridge.models import Teacher, TeacherUnitAssignment, Unit

class Command(BaseCommand):
    help = 'Sync teacher units with TeacherUnitAssignment records'

    def handle(self, *args, **options):
        self.stdout.write('Starting teacher assignment sync...')
        
        # Get all teachers
        teachers = Teacher.objects.all()
        created_count = 0
        
        for teacher in teachers:
            # Get units assigned through the ManyToManyField
            assigned_units = teacher.units.all()
            
            for unit in assigned_units:
                # Check if TeacherUnitAssignment already exists
                assignment, created = TeacherUnitAssignment.objects.get_or_create(
                    teacher=teacher,
                    unit=unit,
                    defaults={
                        'semester': 'Semester 1',
            
                        'is_active': True
                    }
                )
                
                if created:
                    created_count += 1
                    self.stdout.write(f'Created assignment: {teacher.teacher_name} -> {unit.unit_code}')
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully created {created_count} teacher unit assignments')
        ) 