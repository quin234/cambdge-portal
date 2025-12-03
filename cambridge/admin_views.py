import csv
from datetime import datetime
from django.http import HttpResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.db.models import Q
from .models import Result, Course, Student

def calculate_grade(marks):
    if marks >= 80:
        return 'A'
    elif marks >= 70:
        return 'B'
    elif marks >= 60:
        return 'C'
    elif marks >= 50:
        return 'D'
    elif marks >= 40:
        return 'E'
    else:
        return 'F'

@staff_member_required
def results_analysis(request):
    # Get filter parameters
    semester = request.GET.get('semester')
    cohort = request.GET.get('cohort')
    course_code = request.GET.get('course')
    
    # Base queryset
    results = Result.objects.select_related('studentID', 'unit').filter(
        studentID__status='Active'
    ).order_by('studentID__student_name', 'unit__unit_name')
    
    # Apply filters
    if semester:
        results = results.filter(semester=semester)
    
    if cohort:
        results = results.filter(studentID__studentID__icontains=cohort)
    
    if course_code:
        results = results.filter(studentID__course__course_code=course_code)
    
    # Get list of all semesters and courses for filter dropdowns
    semesters = Result.objects.values_list('semester', flat=True).distinct().order_by('semester')
    courses = Course.objects.all().order_by('course_name')
    
    # Recalculate grades based on marks
    for result in results:
        result.grade = calculate_grade(result.total_marks)
    
    # Handle CSV export
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'Results_{semester or "All"}_{cohort or "All"}_{timestamp}.csv'
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        writer = csv.writer(response)
        writer.writerow(['Student Name', 'Admission Number', 'Unit Name', 'Total Marks', 'Grade'])
        
        for result in results:
            writer.writerow([
                result.studentID.student_name,
                result.studentID.studentID,
                result.unit.unit_name,
                result.total_marks,
                result.grade
            ])
        
        return response
    
    context = {
        'results': results,
        'semesters': semesters,
        'courses': courses,
        'selected_semester': semester,
        'selected_cohort': cohort,
        'selected_course': course_code,
        'title': 'Results Analysis'
    }
    
    return render(request, 'cambridge/admin/results_analysis.html', context)