
from django.db import models
from cambridge.models import Student, Course

class OtherCharges(models.Model):
    admission = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='other_charges')
    charge_type = models.CharField(max_length=50, default='Hostel')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.charge_type} - {self.admission.studentID} - {self.amount}"

class ProgramFee(models.Model):
    admission_type = models.CharField(max_length=50)
    term_number = models.PositiveIntegerField()
    total_fee_amount = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = ('admission_type', 'term_number')
        verbose_name = "Program Fee"
        verbose_name_plural = "Program Fees"

    def __str__(self):
        return f"{self.admission_type} - Term {self.term_number}"

class User(models.Model):
    ROLE_CHOICES = [
        ('Admin', 'Admin'),
        ('Principal', 'Principal'),
        ('Accountant', 'Accountant'),
    ]
    username = models.CharField(max_length=150, unique=True)
    full_name = models.CharField(max_length=100)
    password = models.CharField(max_length=128)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    date_created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.full_name} ({self.role})"

class Payment(models.Model):
    PAYMENT_MODE_CHOICES = [
        ('Cash', 'Cash'),
        ('Mpesa', 'Mpesa'),
        ('Bank', 'Bank'),
    ]
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='payments')
    semester = models.PositiveIntegerField()
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    payment_date = models.DateTimeField(auto_now_add=True)
    payment_mode = models.CharField(max_length=10, choices=PAYMENT_MODE_CHOICES)

    def __str__(self):
        return f"{self.student.student_name} - {self.amount_paid} ({self.payment_mode})"
