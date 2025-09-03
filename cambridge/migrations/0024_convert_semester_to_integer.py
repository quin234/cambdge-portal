from django.db import migrations, models

def convert_semester_to_integer(apps, schema_editor):
    """Convert existing string semester values to integers"""
    Student = apps.get_model('cambridge', 'Student')
    
    for student in Student.objects.all():
        try:
            # Handle existing string values like "Semester 1", "Sem 2", etc.
            if isinstance(student.current_semester, str):
                if 'semester' in student.current_semester.lower():
                    # Extract number from "Semester X"
                    semester_num = int(student.current_semester.split()[-1])
                    student.current_semester = semester_num
                elif 'sem' in student.current_semester.lower():
                    # Extract number from "Sem X"
                    semester_num = int(student.current_semester.split()[-1])
                    student.current_semester = semester_num
                else:
                    # Default to 1 if can't parse
                    student.current_semester = 1
                student.save()
        except (ValueError, IndexError):
            # If parsing fails, default to 1
            student.current_semester = 1
            student.save()

def reverse_convert_semester_to_integer(apps, schema_editor):
    """Convert back to string format if needed"""
    Student = apps.get_model('cambridge', 'Student')
    
    for student in Student.objects.all():
        if isinstance(student.current_semester, int):
            student.current_semester = f"Semester {student.current_semester}"
            student.save()

class Migration(migrations.Migration):

    dependencies = [
        ('cambridge', '0023_student_current_semester'),
    ]

    operations = [
        # First convert existing data
        migrations.RunPython(convert_semester_to_integer, reverse_convert_semester_to_integer),
        
        # Then change the field type
        migrations.AlterField(
            model_name='student',
            name='current_semester',
            field=models.IntegerField(
                choices=[(1, 'Semester 1'), (2, 'Semester 2'), (3, 'Semester 3'), 
                         (4, 'Semester 4'), (5, 'Semester 5'), (6, 'Semester 6')],
                default=1,
                help_text='Current academic semester (1-6)',
            ),
        ),
    ]
