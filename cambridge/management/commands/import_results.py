from django.core.management.base import BaseCommand
from cambridge.models import Student, Unit, Result
import openpyxl
import os

class Command(BaseCommand):
    help = 'Import results from Excel file to database'

    def add_arguments(self, parser):
        parser.add_argument('excel_file', type=str, help='Path to the Excel file')
        parser.add_argument('--clear-existing', action='store_true', help='Clear all existing results first')
        parser.add_argument('--sheet', type=str, default='Results', help='Sheet name to read from')

    def handle(self, *args, **options):
        excel_file = options['excel_file']
        clear_existing = options['clear_existing']
        sheet_name = options['sheet']

        if not os.path.exists(excel_file):
            self.stdout.write(
                self.style.ERROR(f'Excel file not found: {excel_file}')
            )
            return

        # Clear existing results if requested
        if clear_existing:
            self.stdout.write("Clearing all existing results...")
            Result.objects.all().delete()
            self.stdout.write(
                self.style.SUCCESS("All existing results cleared!")
            )

        try:
            # Load the Excel workbook
            workbook = openpyxl.load_workbook(excel_file)
            
            # Get the worksheet
            if sheet_name in workbook.sheetnames:
                worksheet = workbook[sheet_name]
            else:
                # Try to get the first sheet
                worksheet = workbook.active
                self.stdout.write(
                    self.style.WARNING(f'Sheet "{sheet_name}" not found. Using first sheet: {worksheet.title}')
                )

            # Read the data
            results_created = 0
            results_updated = 0
            results_skipped = 0
            errors = 0

            # Get the maximum row and column
            max_row = worksheet.max_row
            max_col = worksheet.max_column

            self.stdout.write(f'Reading Excel file: {excel_file}')
            self.stdout.write(f'Sheet: {worksheet.title}')
            self.stdout.write(f'Rows: {max_row}, Columns: {max_col}')

            # Check if first row contains headers
            first_row_values = [worksheet.cell(row=1, column=col).value for col in range(1, max_col + 1)]
            self.stdout.write(f'First row values: {first_row_values}')

            # Determine if first row is header
            has_header = any('student' in str(val).lower() if val else False for val in first_row_values)
            
            if has_header:
                start_row = 2  # Skip header row
                self.stdout.write('First row appears to be header. Starting from row 2.')
            else:
                start_row = 1  # No header, start from first row
                self.stdout.write('No header detected. Starting from row 1.')

            # Process each row
            for row in range(start_row, max_row + 1):
                try:
                    student_id = worksheet.cell(row=row, column=1).value
                    unit_code = worksheet.cell(row=row, column=2).value
                    cat_marks = worksheet.cell(row=row, column=3).value
                    end_term_marks = worksheet.cell(row=row, column=4).value
                    total_marks = worksheet.cell(row=row, column=5).value
                    grade = worksheet.cell(row=row, column=6).value
                    term = worksheet.cell(row=row, column=7).value

                    # Skip empty rows
                    if not student_id or not unit_code:
                        continue

                    # Clean the data
                    student_id = str(student_id).strip()
                    unit_code = str(unit_code).strip()
                    term = str(term).strip() if term else "1"
                    grade = str(grade).strip() if grade else "E"
                    
                    # Convert marks to integers
                    try:
                        cat_marks = int(cat_marks) if cat_marks is not None else 0
                        end_term_marks = int(end_term_marks) if end_term_marks is not None else 0
                        total_marks = int(total_marks) if total_marks is not None else (cat_marks + end_term_marks)
                    except (ValueError, TypeError):
                        cat_marks = 0
                        end_term_marks = 0
                        total_marks = 0

                    # Skip if still empty after cleaning
                    if not student_id or not unit_code:
                        continue

                    # Find student
                    try:
                        student = Student.objects.get(studentID=student_id)
                    except Student.DoesNotExist:
                        self.stdout.write(
                            self.style.WARNING(f'Student not found: {student_id} for unit {unit_code}')
                        )
                        errors += 1
                        continue

                    # Find unit
                    try:
                        unit = Unit.objects.get(unit_code=unit_code)
                    except Unit.DoesNotExist:
                        self.stdout.write(
                            self.style.WARNING(f'Unit not found: {unit_code} for student {student_id}')
                        )
                        errors += 1
                        continue

                    # Check if result already exists
                    existing_result = Result.objects.filter(
                        studentID=student,
                        unit=unit,
                        semester=term
                    ).first()

                    if existing_result:
                        # Update existing result
                        existing_result.total_marks = total_marks
                        existing_result.grade = grade
                        existing_result.save()
                        results_updated += 1
                        self.stdout.write(
                            self.style.SUCCESS(f'Updated result: {student.student_name} - {unit.unit_name} (Term {term})')
                        )
                    else:
                        # Create new result
                        Result.objects.create(
                            studentID=student,
                            unit=unit,
                            semester=term,
                            total_marks=total_marks,
                            grade=grade
                        )
                        results_created += 1
                        if results_created % 100 == 0:  # Show progress every 100 records
                            self.stdout.write(
                                self.style.SUCCESS(f'Created {results_created} results...')
                            )

                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error processing row {row}: {str(e)}')
                    )
                    errors += 1

            # Summary
            self.stdout.write('\n' + '=' * 50)
            self.stdout.write('RESULTS IMPORT SUMMARY')
            self.stdout.write('=' * 50)
            self.stdout.write(f'Results created: {results_created}')
            self.stdout.write(f'Results updated: {results_updated}')
            self.stdout.write(f'Results skipped: {results_skipped}')
            self.stdout.write(f'Errors encountered: {errors}')
            self.stdout.write(f'Total results in database: {Result.objects.count()}')

            # Show sample of imported results
            self.stdout.write('\nSample of imported results:')
            for result in Result.objects.all()[:10]:
                self.stdout.write(
                    f'  - {result.studentID.student_name} - {result.unit.unit_name} - '
                    f'Term {result.semester} - {result.total_marks} marks - Grade {result.grade}'
                )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error reading Excel file: {str(e)}')
            ) 