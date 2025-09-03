from django.core.management.base import BaseCommand
from cambridge.models import Student, Result, Fee, HostelBooking

class Command(BaseCommand):
    help = 'Delete all students from the database'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='Force delete without confirmation')

    def handle(self, *args, **options):
        force = options['force']
        
        # Count existing students
        student_count = Student.objects.count()
        
        if student_count == 0:
            self.stdout.write(
                self.style.WARNING('No students found in the database.')
            )
            return
        
        self.stdout.write(f'Found {student_count} students in the database.')
        
        if not force:
            # Ask for confirmation
            confirm = input(f'Are you sure you want to delete ALL {student_count} students? (yes/no): ')
            if confirm.lower() not in ['yes', 'y']:
                self.stdout.write(
                    self.style.WARNING('Operation cancelled.')
                )
                return
        
        # Delete related records first
        self.stdout.write('Deleting related records...')
        
        # Delete results
        results_deleted = Result.objects.count()
        Result.objects.all().delete()
        self.stdout.write(f'Deleted {results_deleted} result records.')
        
        # Delete fees
        fees_deleted = Fee.objects.count()
        Fee.objects.all().delete()
        self.stdout.write(f'Deleted {fees_deleted} fee records.')
        
        # Delete hostel bookings
        bookings_deleted = HostelBooking.objects.count()
        HostelBooking.objects.all().delete()
        self.stdout.write(f'Deleted {bookings_deleted} hostel booking records.')
        
        # Delete students
        Student.objects.all().delete()
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully deleted all {student_count} students and related records!')
        )
        
        # Verify deletion
        remaining_students = Student.objects.count()
        if remaining_students == 0:
            self.stdout.write(
                self.style.SUCCESS('Database is now empty of students.')
            )
        else:
            self.stdout.write(
                self.style.ERROR(f'Warning: {remaining_students} students still remain in database.')
            ) 