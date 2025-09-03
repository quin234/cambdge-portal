from django.urls import path
from . import views, teacher_views, receptionist_views

app_name = 'cambridge'
urlpatterns = [
    # Student URLs
    path('', views.login_view, name='login'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('courses/', views.courses, name='courses'),
    path('logout/', views.logout_view, name='logout'),
    path('update-hostel-booking/', views.update_hostel_booking, name='update_hostel_booking'),
    path('student-results-print/', views.student_results_print, name='student_results_print'),
    path('student-registered-units-print/', views.student_registered_units_print, name='student_registered_units_print'),
    path('download-registered-units-pdf/', views.download_registered_units_pdf, name='download_registered_units_pdf'),
    
    # Teacher URLs
    path('teacher/login/', teacher_views.teacher_login, name='teacher_login'),
    path('teacher/dashboard/', teacher_views.teacher_dashboard, name='teacher_dashboard'),
    path('teacher/logout/', teacher_views.teacher_logout, name='teacher_logout'),
    path('teacher/unit/<str:unit_code>/students/', teacher_views.teacher_unit_students, name='teacher_unit_students'),
    path('teacher/save-results/', teacher_views.save_student_results, name='save_student_results'),
    path('teacher/filter-results/', teacher_views.teacher_unit_students_filter, name='teacher_unit_students_filter'),
    path('teacher/load-results/', teacher_views.load_teacher_results, name='load_teacher_results'),
    path('teacher/load-students-for-marks/', teacher_views.load_students_for_marks, name='load_students_for_marks'),
    path('teacher/save-student-marks/', teacher_views.save_student_marks, name='save_student_marks'),
    path('teacher/search-available-units/', teacher_views.search_available_units, name='search_available_units'),
    path('teacher/assign-unit-to-teacher/', teacher_views.assign_unit_to_teacher, name='assign_unit_to_teacher'),
    
    # Registered Student Results Entry URLs
    path('teacher/registered-results-entry/', teacher_views.registered_student_results_entry, name='registered_student_results_entry'),
    path('teacher/get-registered-students/', teacher_views.get_registered_students_for_unit, name='get_registered_students_for_unit'),
    path('teacher/save-registered-results/', teacher_views.save_registered_student_results, name='save_registered_student_results'),
    
    # Teacher Attendance URLs
    path('teacher/sign-in/', teacher_views.teacher_sign_in, name='teacher_sign_in'),
    path('teacher/sign-out/', teacher_views.teacher_sign_out, name='teacher_sign_out'),
    path('teacher/attendance-status/', teacher_views.get_teacher_attendance_status, name='get_teacher_attendance_status'),
    path('teacher/weekly-attendance/', teacher_views.get_teacher_weekly_attendance, name='get_teacher_weekly_attendance'),

    
    # API endpoints for admin functionality
    path('api/students-for-unit/', views.get_students_for_unit, name='get_students_for_unit'),
    path('api/teacher-assignments/', views.get_teacher_assignments, name='get_teacher_assignments'),
    path('api/course-units/', views.get_course_units, name='get_course_units'),
    path('api/debug-teacher-assignments/', views.debug_teacher_assignments, name='debug_teacher_assignments'),
    
    # Nominal roll registration
    path('register-next-semester/', views.register_next_semester, name='register_next_semester'),
    
    # Unit registration
    path('register-units/', views.register_units, name='register_units'),

    # Receptionist URLs
    path('receptionist/login/', receptionist_views.receptionist_login, name='receptionist_login'),
    path('receptionist/logout/', receptionist_views.receptionist_logout, name='receptionist_logout'),
    path('receptionist/dashboard/', receptionist_views.receptionist_dashboard, name='receptionist_dashboard'),
    path('receptionist/students/new/', receptionist_views.student_register, name='student_register'),
    path('receptionist/students/<int:student_id>/edit/', receptionist_views.student_update, name='student_update'),
    path('receptionist/reports/', receptionist_views.reports, name='receptionist_reports'),
    # path('receptionist/sign-in/', receptionist_views.receptionist_sign_in, name='receptionist_sign_in'),
    # path('receptionist/sign-out/', receptionist_views.receptionist_sign_out, name='receptionist_sign_out'),
    path('receptionist/attendance-status/', receptionist_views.get_receptionist_attendance_status, name='get_receptionist_attendance_status'),
    path('receptionist/weekly-attendance/', receptionist_views.get_receptionist_weekly_attendance, name='get_receptionist_weekly_attendance'),
]