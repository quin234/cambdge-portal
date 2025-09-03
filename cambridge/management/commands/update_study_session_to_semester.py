from django.core.management.base import BaseCommand
from django.db import transaction
from cambridge.models import Student
import re


class Command(BaseCommand):
    help = "Parse the last integer from study_session and update Student.current_semester accordingly."

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Show what would change without saving')

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)
        updated = 0
        skipped = 0
        total = Student.objects.count()
        pattern = re.compile(r'(\d+)(?!.*\d)')  # last integer in string

        self.stdout.write(self.style.NOTICE(f"Scanning {total} students..."))

        with transaction.atomic():
            for student in Student.objects.all().only('id', 'studentID', 'study_session', 'current_semester'):
                session_value = (student.study_session or '').strip()
                match = pattern.search(session_value)
                if not match:
                    skipped += 1
                    continue
                try:
                    semester_int = int(match.group(1))
                except ValueError:
                    skipped += 1
                    continue

                if semester_int < 1 or semester_int > 12:
                    # Ignore out-of-range integers
                    skipped += 1
                    continue

                if student.current_semester != semester_int:
                    if dry_run:
                        self.stdout.write(f"Would update {student.studentID}: {student.current_semester} -> {semester_int} (from '{session_value}')")
                    else:
                        student.current_semester = semester_int
                        student.save(update_fields=['current_semester'])
                    updated += 1
                else:
                    skipped += 1

            if dry_run:
                transaction.set_rollback(True)

        self.stdout.write(self.style.SUCCESS(f"Done. Updated: {updated}, Skipped: {skipped}, Total: {total}"))


