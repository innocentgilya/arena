"""Create a tournament with the usual rounds, ready for learners to join.

    python manage.py create_tournament --title "Form 3 Maths Cup" --curriculum ke-844 \
        --starts 2027-01-11 --rounds 3 --days 7 --grade "Grade 11" --prize "Certificate and 300 XP"

Round 1 (the qualifier) is open to everyone who joins. Each later round takes
the best from the round before; the last round is the final. Change anything
afterwards in the admin under Learning > Tournaments.
"""
from datetime import datetime, time, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from learning.models import Curriculum, Topic, Tournament, TournamentRound

NAMES = {1: ['Final'], 2: ['Qualifier', 'Final'], 3: ['Qualifier', 'Semi-final', 'Final'],
         4: ['Qualifier', 'Quarter-final', 'Semi-final', 'Final']}
ADVANCE = {2: [10], 3: [32, 8], 4: [64, 32, 8]}
QUESTIONS = [20, 25, 30, 30]
MINUTES = [25, 30, 40, 40]


class Command(BaseCommand):
    help = 'Create a knockout tournament with 1 to 4 rounds.'

    def add_arguments(self, parser):
        parser.add_argument('--title', required=True)
        parser.add_argument('--curriculum', required=True, help='Curriculum code, e.g. 844 or cbc')
        parser.add_argument('--starts', required=True, help='First day of round 1, YYYY-MM-DD')
        parser.add_argument('--rounds', type=int, default=3, choices=[1, 2, 3, 4])
        parser.add_argument('--days', type=int, default=7, help='How long each round stays open')
        parser.add_argument('--grade', default='', help='Only this grade can join, e.g. "Grade 11"')
        parser.add_argument('--topics', default='', help='Comma-separated topic names (default: whole syllabus)')
        parser.add_argument('--prize', default='')
        parser.add_argument('--description', default='')
        parser.add_argument('--draft', action='store_true', help="Don't show it to learners yet")

    def handle(self, *args, **o):
        curriculum = Curriculum.objects.filter(code__iexact=o['curriculum']).first()
        if curriculum is None:
            codes = ', '.join(Curriculum.objects.values_list('code', flat=True))
            raise CommandError(f'No curriculum "{o["curriculum"]}". Choose from: {codes}')
        try:
            day = datetime.strptime(o['starts'], '%Y-%m-%d').date()
        except ValueError:
            raise CommandError('--starts must look like 2027-01-11')
        topics = []
        for name in filter(None, (n.strip() for n in o['topics'].split(','))):
            topic = Topic.objects.filter(curriculum=curriculum, name__iexact=name).first()
            if topic is None:
                raise CommandError(f'No topic "{name}" in {curriculum.short_name}.')
            topics.append(topic)

        t = Tournament.objects.create(
            title=o['title'], curriculum=curriculum, for_grade=o['grade'], prize=o['prize'],
            description=o['description'], is_published=not o['draft'])
        t.topics.set(topics)
        n = o['rounds']
        for i, name in enumerate(NAMES[n]):
            opens = timezone.make_aware(datetime.combine(day + timedelta(days=i * o['days']), time.min))
            TournamentRound.objects.create(
                tournament=t, number=i + 1, name=name, opens_at=opens, closes_at=opens + timedelta(days=o['days']),
                question_count=QUESTIONS[i], time_limit_minutes=MINUTES[i],
                advance=ADVANCE.get(n, [])[i] if i < n - 1 else None)
        self.stdout.write(self.style.SUCCESS(f'Created "{t.title}" with {n} round(s), id {t.id}.'))
