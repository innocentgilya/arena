from django.apps import apps
from django.core.management.base import BaseCommand

from web.pictures import LIMITS, small, webp_name


class Command(BaseCommand):
    help = 'Make pictures uploaded before now small, as new uploads already are. The big originals stay unless --delete.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Say what would change, change nothing.')
        parser.add_argument('--delete', action='store_true', help='Remove each big original once nothing uses it. Back up first.')

    def handle(self, *args, dry_run=False, delete=False, **options):
        before = after = 0
        for label, (name, width, height) in LIMITS.items():
            model = apps.get_model(label)
            for row in model.objects.exclude(**{name: ''}).exclude(**{f'{name}__isnull': True}):
                old = getattr(row, name)
                old_name, storage = old.name, old.storage
                if old_name.endswith('.webp'):
                    continue
                try:
                    with old.open('rb') as f:
                        size, picture = old.size, small(f, width, height)
                except (OSError, ValueError, SyntaxError) as exc:
                    self.stderr.write(f'{label} {row.pk}: skipped, {exc}')
                    continue
                if picture.size >= size:
                    continue
                before, after = before + size, after + picture.size
                self.stdout.write(f'{label} {row.pk}: {size // 1024} KB -> {picture.size // 1024} KB  {old_name}')
                if dry_run:
                    continue
                new_name = storage.save(model._meta.get_field(name).generate_filename(row, webp_name(old_name)), picture)
                model.objects.filter(pk=row.pk).update(**{name: new_name})
                if delete and not model.objects.filter(**{name: old_name}).exists():
                    storage.delete(old_name)
        self.stdout.write(self.style.SUCCESS(f'{before // 1024} KB -> {after // 1024} KB'))
