from django.core.management.base import BaseCommand

from learning import exam_reminders


class Command(BaseCommand):
    help = 'Email learners who asked to be reminded about an exam. Runs daily as part of send_renewal_reminders.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='List who would be emailed, send nothing.')

    def handle(self, *args, dry_run=False, **options):
        sent = 0
        for reminder in exam_reminders.due():
            if dry_run:
                self.stdout.write(f'{reminder.profile.user.email}: {reminder}')
            elif exam_reminders.send(reminder):
                sent += 1
        if not dry_run:
            self.stdout.write(self.style.SUCCESS(f'Sent {sent} exam reminder(s).'))
