from django.urls import path
from . import views, teacher_views, receptionist_views, admin_views

app_name = 'cambridge'
urlpatterns = [
    # Teacher/Student API
    path('teacher/api/search-student/', teacher_views.search_student_by_admission, name='search_student_by_admission'),
    path('teacher/api/list-units/', teacher_views.list_units, name='list_units'),
    # Student URLs
    path('', views.landing, name='landing'),
    path('welcome/', views.landing, name='welcome'),
    path('register/', views.register_student, name='register_student'),
    path('login/', views.login_view, name='login'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('join_club/<int:club_id>/', views.join_club, name='join_club'),
    path('leave_club/<int:club_id>/', views.leave_club, name='leave_club'),
    path('clubs/', views.clubs, name='students_clubs'),
    path('api/clubs/', views.clubs, name='api_clubs'),
    path('api/clubs/<int:club_id>/', views.get_club_details, name='api_club_details'),
    # path('courses/', views.courses, name='courses'),
    path('logout/', views.logout_view, name='logout'),
    path('clubs-and-society/',views.clubs, name='clubs-and-society'),
    path('update-hostel-booking/', views.update_hostel_booking, name='update_hostel_booking'),
    path('student-results-print/', views.student_results_print, name='student_results_print'),
    path('student-registered-units-print/', views.student_registered_units_print, name='student_registered_units_print'),
    path('change-password/', views.change_password, name='change_password'),
    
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
    path('teacher/filter-students/', teacher_views.filter_students, name='filter_students'),
    path('teacher/student/<str:student_id>/performance/', teacher_views.student_performance, name='student_performance'),
    
    # Registered Student Results Entry URLs
    path('teacher/registered-results-entry/', teacher_views.registered_student_results_entry, name='registered_student_results_entry'),
    path('teacher/get-registered-students/', teacher_views.get_registered_students_for_unit, name='get_registered_students_for_unit'),
    path('teacher/save-registered-results/', teacher_views.save_registered_student_results, name='save_registered_student_results'),
    
    # Teacher Attendance URLs
    path('teacher/sign-in/', teacher_views.teacher_sign_in, name='teacher_sign_in'),
    path('teacher/sign-out/', teacher_views.teacher_sign_out, name='teacher_sign_out'),
    
    # Admin Results Analysis
    path('admin/results-analysis/', admin_views.results_analysis, name='results_analysis'),
    path('teacher/attendance-status/', teacher_views.get_teacher_attendance_status, name='get_teacher_attendance_status'),
    path('teacher/weekly-attendance/', teacher_views.get_teacher_weekly_attendance, name='get_teacher_weekly_attendance'),

    
    # API endpoints for admin functionality
    path('api/students-for-unit/', views.get_students_for_unit, name='get_students_for_unit'),
    path('api/teacher-assignments/', views.get_teacher_assignments, name='get_teacher_assignments'),
    path('api/course-units/', views.get_course_units, name='get_course_units'),
    path('api/fetch-course-units/', views.fetch_course_units, name='fetch_course_units'),
    path('api/units-courses/', views.get_units_courses, name='get_units_courses'),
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
    path('receptionist/sign-in/', receptionist_views.receptionist_sign_in, name='receptionist_sign_in'),
    path('receptionist/sign-out/', receptionist_views.receptionist_sign_out, name='receptionist_sign_out'),
    path('receptionist/attendance-status/', receptionist_views.get_receptionist_attendance_status, name='get_receptionist_attendance_status'),
    path('receptionist/weekly-attendance/', receptionist_views.get_receptionist_weekly_attendance, name='get_receptionist_weekly_attendance'),
]