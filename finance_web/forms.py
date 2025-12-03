from django import forms
from .models import (
    ProgramFee, User, Payment
)
from cambridge.models import Student, Course



# ProgramFeeForm definition
class ProgramFeeForm(forms.ModelForm):
    ADMISSION_TYPE_CHOICES = [
        ('Diploma', 'Diploma'),
        ('Certificate', 'Certificate'),
        ('Artisan', 'Artisan'),
        ('InuaJamii', 'InuaJamii'),
    ]
    admission_type = forms.ChoiceField(
        choices=ADMISSION_TYPE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'}),
        label='Admission Type'
    )
    class Meta:
        model = ProgramFee
        fields = ['admission_type', 'term_number', 'total_fee_amount']
        widgets = {
            'term_number': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Term Number'}),
            'total_fee_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '0.00'}),
        }


class UserForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    class Meta:
        model = User
        fields = ['username', 'full_name', 'password', 'role']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'full_name': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-control'}),
        }



# PaymentForm definition
class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ['student', 'semester', 'amount_paid', 'payment_mode']
        widgets = {
            'student': forms.Select(attrs={'class': 'form-control'}),
            'semester': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Semester'}),
            'amount_paid': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '0.00'}),
            'payment_mode': forms.Select(attrs={'class': 'form-control'}),
        }




class StudentSearchForm(forms.Form):
    search = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search by admission number, name, or phone...'
        })
    )
    course = forms.ModelChoiceField(
        queryset=Course.objects.all(),
        required=False,
        empty_label="All Courses",
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    admission_type = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Filter by admission type...'
        })
    )


class PaymentSearchForm(forms.Form):
    student_search = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search by student admission number or name...'
        })
    )
    payment_mode = forms.ChoiceField(
        choices=[('', 'All Payment Modes')] + Payment.PAYMENT_MODE_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )


class ReportForm(forms.Form):
    REPORT_CHOICES = [
        ('student_payments', 'Student Payment Report'),
        ('fee_collection', 'Fee Collection Summary'),
        ('outstanding_balances', 'Outstanding Balances'),
        ('expense_summary', 'Expense Summary'),
        ('budget_vs_actual', 'Budget vs Actual'),
    ]
    
    report_type = forms.ChoiceField(
        choices=REPORT_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    course = forms.ModelChoiceField(
        queryset=Course.objects.all(),
        required=False,
        empty_label="All Courses",
        widget=forms.Select(attrs={'class': 'form-control'})
    )
