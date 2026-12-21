"""Load the Kenyan syllabus (8-4-4 and CBC): maths and History topics, learning paths and notes.

    python manage.py seed_kenya_maths

Safe to run again: existing rows are kept, and questions already present
(same topic and wording) are not duplicated. Starter questions load as DRAFTS.
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from learning.models import Curriculum, GradeLevel, Question, Step, Subject, Topic
from learning import thinking
from learning.syllabus import kenya, subjects


class Command(BaseCommand):
    help = 'Load the Kenyan syllabus (maths and History), learning paths as draft questions, and notes.'

    @transaction.atomic
    def handle(self, *args, **options):
        subjects.load_subjects(Subject)
        by_slug = {s.slug: s for s in Subject.objects.all()}

        grades = {}
        for c in kenya.CURRICULA:
            cur, _ = Curriculum.objects.get_or_create(code=c['code'], defaults={
                'name': c['name'], 'short_name': c['short_name'], 'country': 'KE',
                'description': c['description'], 'order': c['order']})
            for i, (code, name) in enumerate(c['grades'], start=1):
                grades[code], _ = GradeLevel.objects.get_or_create(
                    curriculum=cur, code=code, defaults={'name': name, 'order': i})

        topics = 0
        for slug, (lists_844, lists_cbc) in subjects.SYLLABUS.items():
            subject = by_slug[slug]
            for grade_code, names in lists_844.items():
                for i, name in enumerate(names, start=1):
                    topics += self._topic(grades[grade_code], subject, name, i)[1]
            for grade_code, strands in lists_cbc.items():
                order = 0
                for strand, names in strands:
                    for name in names:
                        order += 1
                        topics += self._topic(grades[grade_code], subject, name, order, strand)[1]

        steps = questions = 0
        for path in subjects.PATHS:
            topic, _ = self._topic(grades[path['grade']], by_slug[subjects.subject_of(path)], path['topic'], 0)
            if not topic.description:
                topic.description = path['description']
                topic.save(update_fields=['description'])
            for n, s in enumerate(path['steps'], start=1):
                step, created = Step.objects.get_or_create(topic=topic, order=n, defaults={
                    'title': s['title'], 'objective': s['objective'],
                    'mastery_questions': 8, 'mastery_accuracy': 80, 'xp_reward': 50})
                steps += created
                for q in s['questions']:
                    questions += self._question(topic, step, q)

        notes = subjects.load_notes(Topic, Step)
        self.stdout.write(self.style.SUCCESS(
            f'Added {topics} topics, {steps} levels, {questions} draft questions and {notes} notes. '
            f'Review drafts in the admin under Learning › Questions (filter Status = Draft).'))

    def _topic(self, grade, subject, name, order, strand=''):
        topic, created = Topic.objects.get_or_create(
            grade=grade, subject=subject, slug=slugify(name),
            defaults={'curriculum': grade.curriculum, 'name': name, 'order': order, 'strand': strand})
        return topic, int(created)

    def _question(self, topic, step, q):
        if isinstance(q, dict):
            fields = {'kind': Question.Kind.NUMERIC, 'difficulty': q['d'], 'answer': q['answer'],
                      'explanation': q['explanation'], 'choices': []}
            stem = q['stem']
        else:
            difficulty, stem, choices, correct, explanation = q
            fields = {'kind': Question.Kind.MCQ, 'difficulty': difficulty, 'choices': choices,
                      'correct_index': correct, 'explanation': explanation}
        _, created = Question.objects.get_or_create(
            topic=topic, stem=stem,
            defaults={**fields, 'step': step, 'status': Question.Status.DRAFT,
                      'source': Question.Source.AI,
                      'thinking_level': thinking.guess(stem, fields['difficulty'], topic.subject.slug)})
        return int(created)
