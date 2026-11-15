"""Resettable, fictional demo data; no external service or personal data."""
from datetime import date, datetime, time, timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from recruit.models import Application, Booking, Job, Slot, User


class Command(BaseCommand):
    help = 'Seed fictional local demo data. --reset erases this application database first.'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Erase ALL data in the configured application database, then seed.')
        parser.add_argument('--base-date', help='Future Asia/Shanghai date YYYY-MM-DD; default: seven days from today.')

    def handle(self, *args, **options):
        try:
            base_date = date.fromisoformat(options['base_date']) if options['base_date'] else timezone.localdate() + timedelta(days=7)
        except ValueError as error:
            raise CommandError('base-date must be YYYY-MM-DD') from error
        start = timezone.make_aware(datetime.combine(base_date, time(9, 0)))
        if start <= timezone.now():
            raise CommandError('base-date must provide a future 09:00 Asia/Shanghai appointment')
        try:
            # Validate every derived appointment before any destructive reset.
            first_end = start + timedelta(minutes=30)
            second_start, second_end = start + timedelta(hours=1), start + timedelta(hours=1, minutes=30)
            third_start, third_end = start + timedelta(days=1), start + timedelta(days=1, minutes=30)
        except OverflowError as error:
            raise CommandError('base-date must leave room for all demo appointments') from error

        with transaction.atomic():
            # PostgreSQL and SQLite both roll back the reset if seeding fails.
            if options['reset']:
                call_command('flush', interactive=False, verbosity=0)
            elif User.objects.exists() or Job.objects.exists():
                raise CommandError('Database is not empty. Use --reset only on an expendable local/demo database.')
            password = 'Pairwise-demo-2026!'

            def user(username, role, display_name, **fields):
                return User.objects.create_user(
                    username=username, email=f'{username}@example.test',
                    password=password, role=role, display_name=display_name, **fields,
                )

            north = user('north', User.Role.EMPLOYER, 'North Studio', company_name='North Studio', company_description='A fictional team building dependable data products.')
            south = user('south', User.Role.EMPLOYER, 'South Works', company_name='South Works', company_description='A fictional studio making thoughtful developer tools.')
            alice = user('alice', User.Role.CANDIDATE, 'Alice Chen', skills=['python', 'sql'], resume='Fictional local demo: Python and SQL projects. This text is private to Alice.')
            bob = user('bob', User.Role.CANDIDATE, 'Bob Lin', skills=['python'], resume='Fictional local demo: Python projects. This text is private to Bob.')
            robin = user('robin', User.Role.CANDIDATE, 'Robin Wu', skills=['rust'], resume='Fictional local demo: Rust projects. This text is private to Robin.')

            data = Job.objects.create(employer=north, title='Data Engineer', description='Build reliable datasets and clear data pipelines.', required_skills=['python', 'sql'])
            analyst = Job.objects.create(employer=north, title='Product Analyst', description='Turn well-defined questions into useful analyses.', required_skills=['python', 'sql'])
            platform = Job.objects.create(employer=south, title='Platform Engineer', description='Develop careful, observable services.', required_skills=['rust'])
            general = Job.objects.create(employer=south, title='Open Application', description='Explore future opportunities with our team. No skills are required for the baseline.', required_skills=[])
            Job.objects.create(employer=north, title='Research Assistant', description='Help prototype and document small experiments.', required_skills=['python'])

            # Alice/Bob/Robin against Data Engineer demonstrate 100/50/0.
            # Any candidate against Open Application demonstrates empty R -> 100.
            race_alice = Application.objects.create(candidate=alice, job=data, status=Application.Status.INTERVIEWING)
            Application.objects.create(candidate=bob, job=data, status=Application.Status.INTERVIEWING)
            Application.objects.create(candidate=robin, job=data, status=Application.Status.REJECTED)
            Application.objects.create(candidate=alice, job=analyst, status=Application.Status.ACCEPTED)
            Application.objects.create(candidate=bob, job=general, status=Application.Status.PENDING)
            Application.objects.create(candidate=robin, job=platform, status=Application.Status.PENDING)
            # Keep race_alice unbooked: both candidates can compete for slot #1.
            Slot.objects.create(employer=north, job=data, start=start, end=first_end)
            Slot.objects.create(employer=north, job=analyst, start=second_start, end=second_end)
            Slot.objects.create(employer=south, job=platform, start=third_start, end=third_end)

        self.stdout.write(self.style.SUCCESS(f'Seeded local demo: {User.objects.count()} users, {Job.objects.count()} jobs, {Application.objects.count()} applications, {Slot.objects.count()} future slots.'))
        self.stdout.write(f'Local/demo only: alice, bob, robin, north, south / {password}')
        self.stdout.write(f'Appointment base: {start.isoformat()} (Asia/Shanghai). alice application #{race_alice.pk} and bob can race for slot #1.')
