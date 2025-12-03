from django.core.management.base import BaseCommand
from cambridge.models import Club, Teacher

class Command(BaseCommand):
    help = 'Create sample clubs for testing'

    def handle(self, *args, **options):
        # Create sample clubs if they don't exist
        clubs_data = [
            {
                'name': 'Debate Society',
                'description': 'Join our vibrant debate society where students engage in intellectual discussions, improve public speaking skills, and participate in competitive debates. We host weekly meetings and participate in inter-school competitions.',
                'is_active': True
            },
            {
                'name': 'Science Club',
                'description': 'Explore the fascinating world of science through experiments, research projects, and scientific discussions. Perfect for students passionate about STEM subjects.',
                'is_active': True
            },
            {
                'name': 'Art & Culture Society',
                'description': 'Express your creativity through various art forms including painting, music, drama, and cultural activities. We organize exhibitions and cultural events throughout the year.',
                'is_active': True
            },
            {
                'name': 'Sports Club',
                'description': 'Stay active and healthy through various sports activities including football, basketball, athletics, and fitness programs. We organize tournaments and fitness challenges.',
                'is_active': True
            },
            {
                'name': 'Environmental Club',
                'description': 'Make a difference in environmental conservation through awareness campaigns, tree planting activities, and sustainable living initiatives. Help create a greener campus.',
                'is_active': True
            },
            {
                'name': 'Photography Society',
                'description': 'Capture moments and tell stories through photography. Learn various photography techniques, participate in photo walks, and showcase your work in exhibitions.',
                'is_active': True
            }
        ]

        created_count = 0
        for club_data in clubs_data:
            club, created = Club.objects.get_or_create(
                name=club_data['name'],
                defaults={
                    'description': club_data['description'],
                    'is_active': club_data['is_active']
                }
            )
            if created:
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(f'Created club: {club.name}')
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'Club already exists: {club.name}')
                )

        self.stdout.write(
            self.style.SUCCESS(f'Successfully created {created_count} new clubs')
        )
