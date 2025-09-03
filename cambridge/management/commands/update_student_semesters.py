from django.core.management.base import BaseCommand
from cambridge.models import Student

class Command(BaseCommand):
    help = 'Update existing students to have proper current_semester values'

    def handle(self, *args, **options):
        # Get all students
        students = Student.objects.all()
        updated_count = 0
        
        for student in students:
            # Check if current_semester needs updating based on study_session
            if 'sem' in student.study_session.lower():
                try:
                    # Extract number from study_session like "Sem 2" -> "Semester 2"
                    parts = student.study_session.split()
                    if len(parts) > 1 and parts[1].isdigit():
                        semester_num = parts[1]
                        expected_semester = f"Semester {semester_num}"
                        
                        # Only update if different
                        if student.current_semester != expected_semester:
                            student.current_semester = expected_semester
                            student.save()
                            updated_count += 1
                            self.stdout.write(
                                self.style.SUCCESS(
                                    f'Updated student {student.studentID} ({student.student_name}): '
                                    f'study_session="{student.study_session}" -> current_semester="{student.current_semester}"'
                                )
                            )
                except Exception as e:
                    self.stdout.write(
                        self.style.WARNING(
                            f'Could not parse semester from study_session "{student.study_session}" for student {student.studentID}: {e}'
                        )
                    )
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully updated {updated_count} students with current_semester values'
            )
        )
