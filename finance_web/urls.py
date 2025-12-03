from django.urls import path
from . import views

app_name = 'finance_web'

urlpatterns = [
    # Authentication
    path('login/', views.finance_login, name='login'),
    path('logout/', views.finance_logout, name='logout'),
    
    # Dashboard
    path('', views.dashboard, name='dashboard'),
    
    # Students
    path('students/', views.student_list, name='student_list'),
    path('students/<int:student_id>/', views.student_detail, name='student_detail'),
    path('students/<int:student_id>/payment/', views.add_payment, name='add_payment'),

    
    # Courses
    path('courses/', views.course_list, name='course_list'),
    
    # Fee Structures
    path('fee-structures/', views.fee_structure_list, name='fee_structure_list'),
    
#     # Payments
    path('payments/', views.payment_list, name='payment_list'),
    

    # Settings
    path('settings/', views.settings, name='settings'),
]

