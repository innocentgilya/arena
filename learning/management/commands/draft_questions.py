"""Draft new questions with Claude. They are saved as DRAFTS for a person to review.

    python manage.py draft_questions --topic 42 --count 10
    python manage.py draft_questions --step 7 --count 15 --difficulty 3
    python manage.py draft_questions --topic 42 --count 5 --dry-run   # print, don't save

Needs Anthropic credentials: `ant auth login` on your machine, or ANTHROPIC_API_KEY on a server.
"""
from typing import List, Literal, Optional

import anthropic
from django.core.management.base import BaseCommand, CommandError
from pydantic import BaseModel, Field

from learning.models import Question, Step, Topic

MODEL = 'claude-opus-5-5'


class DraftQuestion(BaseModel):
    kind: Literal['mcq', 'numeric']
    difficulty: int = Field(description='1 (easy) to 5 (hard)')
    stem: str = Field(description='Question text; all maths in LaTeX between $...$')
    choices: List[str] = Field(description='Exactly 4 options for mcq; empty list for numeric')
    correct_index: Optional[int] = Field(description='Index 0-3 of the right option; null for numeric')
    answer: str = Field(description='Numeric answer such as 12, -0.5 or 2/3; empty string for mcq')
    explanation: str = Field(description='Short worked solution a student can follow')
    hint: str = Field(description='One-line nudge that does not give the answer away')


class DraftBatch(BaseModel):
    questions: List[DraftQuestion]


SYSTEM = """You write maths practice questions for Kenyan secondary school students.

Rules:
- Follow the named curriculum and grade exactly (Kenya 8-4-4/KCSE or CBC Junior School). Stay inside the topic and level given; do not use methods from later grades.
- Write every mathematical expression in LaTeX between single dollar signs, e.g. $\\log_{2} 8 = 3$. Use \\dfrac for fractions in the stem.
- Word problems should use Kenyan settings where natural: Kenya shillings (KSh), local towns, matatus, shambas, school events.
- Multiple choice: exactly 4 options, one correct, distractors built from the mistakes students really make. Vary which position is correct.
- Numeric questions need a single exact answer (integer, decimal or simple fraction).
- Work out every answer yourself before writing it, and make the explanation show the steps.
- Mix difficulties across the requested range. No two questions should test the same thing in the same way.
- Avoid duplicating any of the existing questions you are shown."""


class Command(BaseCommand):
    help = 'Use Claude to draft questions for a topic or learning-path level (saved as drafts).'

    def add_arguments(self, parser):
        parser.add_argument('--topic', type=int, help='Topic id')
        parser.add_argument('--step', type=int, help='Level (step) id; implies its topic')
        parser.add_argument('--count', type=int, default=10)
        parser.add_argument('--difficulty', type=str, default='1-4', help='Range, e.g. 2-4')
        parser.add_argument('--numeric-share', type=int, default=20,
                            help='Roughly what percent should be numeric-answer questions')
        parser.add_argument('--dry-run', action='store_true', help='Print the drafts without saving')

    def handle(self, *args, **opts):
        step = Step.objects.select_related('topic').filter(id=opts['step']).first() if opts['step'] else None
        topic = step.topic if step else Topic.objects.filter(id=opts['topic']).first()
        if topic is None:
            raise CommandError('Give an existing --topic or --step id (see the admin for ids).')
        count = max(1, min(opts['count'], 40))
        low, _, high = opts['difficulty'].partition('-')
        low, high = int(low), int(high or low)

        existing = list(Question.objects.filter(topic=topic).exclude(status=Question.Status.REJECTED)
                        .values_list('stem', flat=True)[:80])
        level = (f'Level {step.order} of the learning path: "{step.title}". Objective: {step.objective}\n'
                 if step else '')
        prompt = (
            f'Curriculum: {topic.curriculum.name}\nGrade: {topic.grade.name}\n'
            f'Subject: {topic.subject.name}\n'
            + (f'Strand: {topic.strand}\n' if topic.strand else '')
            + f'Topic: {topic.name}\n{level}'
            + (f'Topic notes: {topic.description}\n' if topic.description else '')
            + f'\nWrite {count} new questions, difficulty between {low} and {high}. '
              f'About {opts["numeric_share"]}% should be numeric-answer questions, the rest multiple choice.\n'
            + ('\nExisting questions (do not repeat these):\n' + '\n'.join(f'- {s}' for s in existing)
               if existing else '')
        )

        self.stdout.write(f'Asking {MODEL} for {count} questions on "{topic}"…')
        client = anthropic.Anthropic()
        try:
            with client.beta.messages.stream(
                model=MODEL,
                max_tokens=32000,
                system=SYSTEM,
                messages=[{'role': 'user', 'content': prompt}],
                thinking={'type': 'adaptive'},
                output_config={'effort': 'high'},
                output_format=DraftBatch,
                betas=['server-side-fallback-2026-07-01'],
                fallbacks='default',
            ) as stream:
                response = stream.get_final_message()
        except anthropic.AuthenticationError:
            raise CommandError('Not signed in to the Claude API. Run `ant auth login` '
                               '(or set ANTHROPIC_API_KEY) and try again.')
        except anthropic.APIStatusError as e:
            raise CommandError(f'Claude API error {e.status_code}: {e.message}')
        except anthropic.APIConnectionError:
            raise CommandError('Could not reach the Claude API. Check your internet connection.')

        if response.stop_reason == 'refusal':
            raise CommandError('The request was declined. Try rewording the topic notes.')
        if response.stop_reason == 'max_tokens':
            raise CommandError('The answer was cut off. Ask for fewer questions with --count.')
        batch = response.parsed_output
        if batch is None:
            raise CommandError('No questions came back. Try again.')

        saved = skipped = 0
        for d in batch.questions:
            problem = self._problem(d)
            if problem:
                skipped += 1
                self.stdout.write(self.style.WARNING(f'  skipped ({problem}): {d.stem[:70]}'))
                continue
            if opts['dry_run']:
                self.stdout.write(f'\n[{d.kind}, difficulty {d.difficulty}] {d.stem}')
                for i, c in enumerate(d.choices):
                    self.stdout.write(f'   {"✔" if i == d.correct_index else " "} {c}')
                if d.kind == 'numeric':
                    self.stdout.write(f'   answer: {d.answer}')
                self.stdout.write(f'   → {d.explanation}')
                continue
            Question.objects.create(
                topic=topic, step=step, kind=d.kind, difficulty=max(1, min(d.difficulty, 5)),
                stem=d.stem, choices=d.choices if d.kind == 'mcq' else [],
                correct_index=d.correct_index if d.kind == 'mcq' else None,
                answer=d.answer if d.kind == 'numeric' else '', explanation=d.explanation,
                hint=d.hint[:300], status=Question.Status.DRAFT, source=Question.Source.AI)
            saved += 1

        u = response.usage
        self.stdout.write(self.style.SUCCESS(
            f'\n{"Previewed" if opts["dry_run"] else "Saved"} {len(batch.questions) - skipped} drafts'
            f'{"" if opts["dry_run"] else f" ({saved} saved)"}, skipped {skipped}. '
            f'Tokens: {u.input_tokens} in, {u.output_tokens} out.'))
        if saved:
            self.stdout.write('Review them in the admin: Learning › Questions, filter Status = Draft.')

    @staticmethod
    def _problem(d):
        if d.kind == 'mcq':
            if len(d.choices) != 4:
                return 'needs 4 options'
            if d.correct_index is None or not 0 <= d.correct_index < 4:
                return 'no valid correct option'
            if len(set(d.choices)) != 4:
                return 'duplicate options'
        elif not d.answer.strip():
            return 'no answer'
        if Question.objects.filter(stem=d.stem).exists():
            return 'duplicate'
        return None
