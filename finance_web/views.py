from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.db.models import Sum, Count, Q, F
from django.http import JsonResponse, HttpResponse
from django.core.paginator import Paginator
from django.utils import timezone
from datetime import datetime, date
from decimal import Decimal
import json

from .models import (
    ProgramFee, User, Payment
)
from .forms import (
    ProgramFeeForm, UserForm,
    PaymentForm
)
from .forms_other_charges import OtherChargesForm
from cambridge.models import Student, Course

# AJAX modal for student payment details
@login_required
def student_detail_modal(request, student_id):
    student = get_object_or_404(Student, id=student_id)
    payments = Payment.objects.filter(student=student).order_by('-payment_date')
    total_paid = payments.aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
    from .models import OtherCharges
    total_billed = ProgramFee.objects.filter(
        admission_type=student.admission_type,
        term_number__lte=student.current_semester
    ).aggregate(total=Sum('total_fee_amount'))['total'] or Decimal('0.00')
    other_charges = OtherCharges.objects.filter(admission=student).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_billed += other_charges
    balance = total_billed - total_paid
    return render(request, 'finance_web/student_detail_modal.html', {
        'student': student,
        'payments': payments,
        'total_billed': total_billed,
        'total_paid': total_paid,
        'balance': balance,
    })

# AJAX endpoint for payment submission
@csrf_exempt
@login_required
def add_payment_ajax(request, student_id):
    if request.method == 'POST':
        student = get_object_or_404(Student, id=student_id)
        try:
            amount_paid = Decimal(request.POST.get('amount_paid', '0'))
            semester = int(request.POST.get('semester', student.current_semester))
            payment_mode = request.POST.get('payment_mode', 'Cash')
            if amount_paid <= 0:
                return JsonResponse({'success': False, 'message': 'Amount must be greater than zero.'})
            Payment.objects.create(
                student=student,
                semester=semester,
                amount_paid=amount_paid,
                payment_mode=payment_mode
            )
            return JsonResponse({'success': True, 'message': f'Payment of {amount_paid} recorded successfully.'})
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
    return JsonResponse({'success': False, 'message': 'Invalid request.'})
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.db.models import Sum, Count, Q, F
from django.http import JsonResponse, HttpResponse
from django.core.paginator import Paginator
from django.utils import timezone
from datetime import datetime, date
from decimal import Decimal
import json

from .models import (
    ProgramFee, User, Payment
)
from .forms import (
    ProgramFeeForm, UserForm,
    PaymentForm
)
from cambridge.models import Student, Course

@login_required
def settings(request):
    """Settings page for finance, including fee structure creation."""
    from .forms_fee_edit import ProgramFeeEditForm
    edit_id = request.POST.get('edit_id')
    edit_form = None
    other_charges_form = OtherChargesForm()
    if request.method == 'POST' and 'delete' in request.POST and edit_id:
        fee = ProgramFee.objects.get(id=edit_id)
        fee.delete()
        messages.success(request, 'Fee structure deleted successfully!')
        return redirect('finance_web:settings')
    elif request.method == 'POST' and 'add_other_charge' in request.POST:
        other_charges_form = OtherChargesForm(request.POST)
        form = ProgramFeeForm()
        if other_charges_form.is_valid():
            other_charges_form.save()
            messages.success(request, 'Other charge added successfully!')
            return redirect('finance_web:settings')
    elif request.method == 'POST':
        form = ProgramFeeForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Fee structure added successfully!')
            return redirect('finance_web:settings')
    else:
        form = ProgramFeeForm()
    fees = ProgramFee.objects.all().order_by('admission_type', 'term_number')
    # Pass edit form and id to template if editing
    return render(request, 'finance_web/settings.html', {'form': form, 'fees': fees, 'other_charges_form': other_charges_form})

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.db.models import Sum, Count, Q, F
from django.http import JsonResponse, HttpResponse
from django.core.paginator import Paginator
from django.utils import timezone
from datetime import datetime, date
from decimal import Decimal
import json

@login_required
def fee_structure_list(request):
    """Display a list of all program fee structures."""
    fees = ProgramFee.objects.all()
    return render(request, 'finance_web/fee_structure_list.html', {'fees': fees})

from .models import (
    ProgramFee, User, Payment
)
from .forms import (
    ProgramFeeForm, UserForm,
    PaymentForm
)
from cambridge.models import Student, Course

def finance_login(request):
    """Finance system login view"""
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            return redirect('finance_web:dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    return render(request, 'finance_web/login.html')


@login_required
def finance_logout(request):
    """Finance system logout view"""
    logout(request)
    messages.info(request, 'You have been logged out successfully.')
    return redirect('finance_web:login')


@login_required
def dashboard(request):
    """Dashboard: List students with name, admission number, total billed, total paid, and balance."""
    students = Student.objects.all()
    student_data = []
    from .models import OtherCharges
    for s in students:
        # Calculate total paid
        total_paid = s.payments.aggregate(total=Sum('amount_paid'))['total'] or Decimal('0.00')
        # Calculate total billed: sum of ProgramFee for student's admission_type up to current_semester, plus OtherCharges
        total_billed = ProgramFee.objects.filter(
            admission_type=s.admission_type,
            term_number__lte=s.current_semester
        ).aggregate(total=Sum('total_fee_amount'))['total'] or Decimal('0.00')
        other_charges = OtherCharges.objects.filter(admission=s).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
        total_billed += other_charges
        balance = total_billed - total_paid
        student_data.append({
            'name': getattr(s, 'student_name', ''),
            'admission_number': getattr(s, 'studentID', ''),
            'total_billed': total_billed,
            'total_paid': total_paid,
            'balance': balance,
        })
    context = {
        'user': request.user,
        'students': student_data,
    }
    return render(request, 'finance_web/dashboard.html', context)


@login_required
def student_list(request):
    """List all students with finance info"""
    students = Student.objects.filter(is_active=True).select_related('course')
    search = request.GET.get('search')
    course = request.GET.get('course')
    if search:
        students = students.filter(
            Q(adm_number__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(phone_number__icontains=search)
        )
    if course:
        students = students.filter(course__id=course)
    students = students.annotate(
        total_paid=Sum('payment__amount_paid')
    )
    paginator = Paginator(students, 20)
    page_number = request.GET.get('page')
    students = paginator.get_page(page_number)
    context = {
        'students': students,
        'user': request.user,
    }
    return render(request, 'finance_web/student_list.html', context)


@login_required
def student_detail(request, student_id):
    """Detailed view of a student with finance info"""
    student = get_object_or_404(Student, id=student_id)
    payments = Payment.objects.filter(student=student).order_by('-payment_date')
    context = {
        'student': student,
        'payments': payments,
        'user': request.user,
    }
    return render(request, 'finance_web/student_detail.html', context)


@login_required
def add_payment(request, student_id):
    """Add payment for a student"""
    student = get_object_or_404(Student, id=student_id)
    if request.method == 'POST':
        form = PaymentForm(request.POST)
        if form.is_valid():
            payment = form.save(commit=False)
            payment.student = student
            payment.save()
            messages.success(request, f'Payment of {payment.amount_paid} recorded successfully.')
            return redirect('finance_web:student_detail', student_id=student.id)
    else:
        form = PaymentForm()
    context = {
        'form': form,
        'student': student,
        'user': request.user,
    }
    return render(request, 'finance_web/add_payment.html', context)





@login_required
def course_list(request):
    """List all courses"""
    courses = Course.objects.all().order_by('course_code')
    context = {
        'courses': courses,
        'user': request.user,
    }
    return render(request, 'finance_web/course_list.html', context)


@login_required
def payment_list(request):
    """List all payments and provide a form to add a new payment."""
    # Show all students, even those who have not paid
    all_students = Student.objects.all().order_by('student_name')
    # Get payments as before
    payments = Payment.objects.select_related('student').order_by('-payment_date')
    paginator = Paginator(payments, 20)
    page_number = request.GET.get('page')
    payments = paginator.get_page(page_number)

    if request.method == 'POST':
        form = PaymentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Payment Saved successfully!')
            return redirect('finance_web:payment_list')
    else:
        form = PaymentForm()

    context = {
        'payments': payments,
        'form': form,
        'user': request.user,
        'all_students': all_students,
    }
    return render(request, 'finance_web/payment_list.html', context)




















