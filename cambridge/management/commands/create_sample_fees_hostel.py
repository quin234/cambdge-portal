from django.core.management.base import BaseCommand
from django.utils import timezone
from cambridge.models import Student, Fee, HostelBooking
from datetime import date, timedelta

class Command(BaseCommand):
    help = 'Create sample fee and hostel booking data for testing'

    def handle(self, *args, **options):
        self.stdout.write('Creating sample fee and hostel booking data...')
        
        # Get all students
        students = Student.objects.all()
        
        if not students.exists():
            self.stdout.write(self.style.ERROR('No students found. Please create students first.'))
            return
        
        current_term = "Term 2 - 2025"
        due_date = date(2025, 3, 15)  # March 15, 2025
        
        created_fees = 0
        created_hostel_bookings = 0
        
        for student in students:
            # Create fee record
            fee, created = Fee.objects.get_or_create(
                student=student,
                term=current_term,
                defaults={
                    'amount_due': 45000.00,
                    'amount_paid': 20000.00,
                    'due_date': due_date,
                    'is_paid': False
                }
            )
            
            if created:
                created_fees += 1
                self.stdout.write(f'Created fee record for {student.student_name}')
            
            # Create hostel booking record
            hostel_booking, created = HostelBooking.objects.get_or_create(
                student=student,
                term=current_term,
                defaults={
                    'is_booked': False,
                    'confirmation_policy_accepted': False,
                    'room_type': 'Shared Room (2 students)',
                    'hostel_fee': 25000.00
                }
            )
            
            if created:
                created_hostel_bookings += 1
                self.stdout.write(f'Created hostel booking record for {student.student_name}')
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully created {created_fees} fee records and {created_hostel_bookings} hostel booking records.'
            )
        )
        
        # Display summary
        total_fees = Fee.objects.count()
        total_hostel_bookings = HostelBooking.objects.count()
        
        self.stdout.write(f'Total fee records: {total_fees}')
        self.stdout.write(f'Total hostel booking records: {total_hostel_bookings}')
        
        # Show some sample data
        if Fee.objects.exists():
            sample_fee = Fee.objects.first()
            self.stdout.write(f'Sample fee - Student: {sample_fee.student.student_name}, '
                            f'Amount Due: KSh {sample_fee.amount_due}, '
                            f'Amount Paid: KSh {sample_fee.amount_paid}, '
                            f'Balance: KSh {sample_fee.balance}')
        
        if HostelBooking.objects.exists():
            sample_booking = HostelBooking.objects.first()
            self.stdout.write(f'Sample hostel booking - Student: {sample_booking.student.student_name}, '
                            f'Booked: {sample_booking.is_booked}, '
                            f'Room Type: {sample_booking.room_type}, '
                            f'Fee: KSh {sample_booking.hostel_fee}') 