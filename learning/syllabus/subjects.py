"""Subjects on the Learn page, and loading the "Before you start" notes.

Used by the 0004 migration and by `manage.py seed_kenya_maths`, so both stay in step.
Maths and History have content; the others show as "Coming soon" until they are switched on
in the admin (Learning > Subjects > Is available).
"""
from . import kenya, logarithms, paths_844, paths_844_form3, paths_cbc, paths_history
from .notes import NOTES

# slug, name, Phosphor icon, colour, available
SUBJECTS = [
    ('mathematics', 'Mathematics', 'math-operations', '#1769e8', True),
    ('physics', 'Physics', 'atom', '#3b82f6', False),
    ('chemistry', 'Chemistry', 'flask', '#0a3d8f', False),
    ('biology', 'Biology', 'dna', '#0056b3', False),
    ('geography', 'Geography', 'globe-hemisphere-east', '#1769e8', False),
    ('history', 'History', 'scroll', '#0a3d8f', True),
    ('social-studies', 'Social Studies', 'users-three', '#0056b3', False),
    ('music', 'Music', 'music-notes', '#3b82f6', False),
]


# Every learning path, with the subject it belongs to (maths unless the path says otherwise).
PATHS = logarithms.PATHS + paths_844.PATHS + paths_844_form3.PATHS + paths_cbc.PATHS + paths_history.PATHS

# Syllabus topic lists per subject, for topics that don't have a learning path yet:
# subject slug -> (8-4-4 lists by grade, CBC lists by grade as [(strand, [names])])
SYLLABUS = {
    'mathematics': (kenya.MATHS_844, kenya.MATHS_CBC),
    'history': (kenya.HISTORY_844, {}),
}


def subject_of(path):
    return path.get('subject', 'mathematics')


def load_subjects(Subject):
    """Create missing subjects. An existing subject keeps whatever the admin set."""
    for order, (slug, name, icon, color, available) in enumerate(SUBJECTS, start=1):
        subject, created = Subject.objects.get_or_create(slug=slug, defaults={
            'name': name, 'icon': icon, 'color': color, 'is_available': available, 'order': order})
        if not created and subject.icon == 'book-open' and icon != 'book-open':
            subject.icon = icon  # first run after the icon field was added
            subject.save(update_fields=['icon'])


def load_notes(Topic, Step):
    """Fill blank notes on the topics and levels that have a learning path. Edited notes are kept."""
    filled = 0
    for path in PATHS:
        notes = NOTES.get(path['topic'])
        if not notes:
            continue
        topic = Topic.objects.filter(grade__code=path['grade'], name=path['topic'],
                                     subject__slug=subject_of(path)).first()
        if topic is None:
            continue
        if not topic.notes and notes.get('intro'):
            topic.notes = notes['intro'].strip()
            topic.save(update_fields=['notes'])
            filled += 1
        for order, text in enumerate(notes.get('levels', []), start=1):
            step = Step.objects.filter(topic=topic, order=order).first()
            if step is not None and not step.notes:
                step.notes = text.strip()
                step.save(update_fields=['notes'])
                filled += 1
    return filled
