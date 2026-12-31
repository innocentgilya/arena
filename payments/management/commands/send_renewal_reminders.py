from django.core.management import call_command
from django.core.management.base import BaseCommand

from payments import reminders


class Command(BaseCommand):
    help = 'Email people whose StudyArena plan ends soon or has just ended, then send exam reminders and Sunday parent reports. Run once a day.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='List who would be emailed, send nothing.')

    def handle(self, *args, dry_run=False, **options):
        sent = 0
        for payment, kind, days_left in reminders.due():
            if dry_run:
                self.stdout.write(f'{payment.user.email}: {kind} ({days_left} days left)')
            elif reminders.send(payment, kind, days_left):
                sent += 1
        if not dry_run:
            self.stdout.write(self.style.SUCCESS(f'Sent {sent} renewal reminder(s).'))
        call_command('send_exam_reminders', dry_run=dry_run, stdout=self.stdout)
        call_command('send_parent_reports', dry_run=dry_run, stdout=self.stdout)
