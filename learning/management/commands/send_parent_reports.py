from django.core.management.base import BaseCommand

from learning import parent_reports


class Command(BaseCommand):
    help = 'Email parents their weekly progress report. Runs daily with send_renewal_reminders; sends on Sundays.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='List who would be emailed, send nothing.')

    def handle(self, *args, dry_run=False, **options):
        sent = 0
        for user in parent_reports.due():
            if dry_run:
                self.stdout.write(f'{user.email}: weekly report')
            elif parent_reports.send(user):
                sent += 1
        if not dry_run:
            self.stdout.write(self.style.SUCCESS(f'Sent {sent} parent report(s).'))
