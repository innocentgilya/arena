from django.db import migrations


def open_history(apps, schema_editor):
    """History now has Form 1 content, so show it on the Learn page instead of "Coming soon"."""
    Subject = apps.get_model('learning', 'Subject')
    Subject.objects.filter(slug='history').update(is_available=True)


def close_history(apps, schema_editor):
    apps.get_model('learning', 'Subject').objects.filter(slug='history').update(is_available=False)


class Migration(migrations.Migration):
    dependencies = [('learning', '0004_subjects_and_notes')]
    operations = [migrations.RunPython(open_history, close_history)]
