from models import Results, Student
student = Student.objects.get(id=4)
print(student)