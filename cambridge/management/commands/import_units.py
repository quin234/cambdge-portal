from django.core.management.base import BaseCommand
from cambridge.models import Unit
import openpyxl
import os

class Command(BaseCommand):
    help = 'Import units from Excel file to database'

    def add_arguments(self, parser):
        parser.add_argument('excel_file', type=str, help='Path to the Excel file')
        parser.add_argument('--clear-existing', action='store_true', help='Clear all existing units first')
        parser.add_argument('--sheet', type=str, default='Units', help='Sheet name to read from')

    def handle(self, *args, **options):
        excel_file = options['excel_file']
        clear_existing = options['clear_existing']
        sheet_name = options['sheet']

        if not os.path.exists(excel_file):
            self.stdout.write(
                self.style.ERROR(f'Excel file not found: {excel_file}')
            )
            return

        # Clear existing units if requested
        if clear_existing:
            self.stdout.write("Clearing all existing units...")
            Unit.objects.all().delete()
            self.stdout.write(
                self.style.SUCCESS("All existing units cleared!")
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
            units_created = 0
            units_updated = 0
            units_skipped = 0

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
            has_header = any('unit' in str(val).lower() if val else False for val in first_row_values)
            
            if has_header:
                start_row = 2  # Skip header row
                self.stdout.write('First row appears to be header. Starting from row 2.')
            else:
                start_row = 1  # No header, start from first row
                self.stdout.write('No header detected. Starting from row 1.')

            # Process each row
            for row in range(start_row, max_row + 1):
                try:
                    unit_code = worksheet.cell(row=row, column=1).value
                    unit_name = worksheet.cell(row=row, column=2).value

                    # Skip empty rows
                    if not unit_code or not unit_name:
                        continue

                    # Clean the data
                    unit_code = str(unit_code).strip()
                    unit_name = str(unit_name).strip()

                    # Skip if still empty after cleaning
                    if not unit_code or not unit_name:
                        continue

                    # Check if unit already exists
                    existing_unit = Unit.objects.filter(unit_code=unit_code).first()

                    if existing_unit:
                        # Update existing unit
                        if existing_unit.unit_name != unit_name:
                            existing_unit.unit_name = unit_name
                            existing_unit.save()
                            units_updated += 1
                            self.stdout.write(
                                self.style.SUCCESS(f'Updated unit: {unit_name} ({unit_code})')
                            )
                        else:
                            units_skipped += 1
                    else:
                        # Create new unit
                        Unit.objects.create(
                            unit_code=unit_code,
                            unit_name=unit_name
                        )
                        units_created += 1
                        self.stdout.write(
                            self.style.SUCCESS(f'Created unit: {unit_name} ({unit_code})')
                        )

                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error processing row {row}: {str(e)}')
                    )

            # Summary
            self.stdout.write('\n' + '=' * 50)
            self.stdout.write('UNIT IMPORT SUMMARY')
            self.stdout.write('=' * 50)
            self.stdout.write(f'Units created: {units_created}')
            self.stdout.write(f'Units updated: {units_updated}')
            self.stdout.write(f'Units skipped: {units_skipped}')
            self.stdout.write(f'Total units in database: {Unit.objects.count()}')

            # Show sample of imported units
            self.stdout.write('\nSample of imported units:')
            for unit in Unit.objects.all()[:10]:
                self.stdout.write(f'  - {unit.unit_code}: {unit.unit_name}')

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error reading Excel file: {str(e)}')
            ) 