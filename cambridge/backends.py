from django.contrib.auth.backends import BaseBackend
from django.contrib.auth.models import User
from .models import Student, Teacher

class StudentAuthBackend(BaseBackend):
    def authenticate(self, request, studentID=None, password=None):
        try:
            student = Student.objects.get(studentID=studentID, password=password)
            return student
        except Student.DoesNotExist:
            return None

    def get_user(self, user_id):
        try:
            return Student.objects.get(pk=user_id)
        except Student.DoesNotExist:
            return None

class TeacherAuthBackend(BaseBackend):
    def authenticate(self, request, teacher_id=None, password=None):
        try:
            teacher = Teacher.objects.get(teacher_id=teacher_id, password=password, is_active=True)
            return teacher
        except Teacher.DoesNotExist:
            return None

    def get_user(self, user_id):
        try:
            return Teacher.objects.get(pk=user_id)
        except Teacher.DoesNotExist:
            return None 