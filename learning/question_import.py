"""Add questions from a spreadsheet (.xlsx or .csv), with diagram pictures alongside it.

    result = check(sheet, pictures)   # reads everything, changes nothing
    save(result)                      # saves the good rows as drafts for review

The Excel template comes from workbook(), so its columns always match what check() reads.
"""
import csv
import datetime
import difflib
import io
import math
import re
from dataclasses import dataclass, field

from django.core.files.base import ContentFile
from django.db import transaction
from PIL import Image, ImageOps

from . import engine, thinking
from .models import Curriculum, Question, Step, Topic

MAX_ROWS = 300
MAX_PICTURES = 80
MAX_FILE = 5 * 1024 * 1024
MAX_TOTAL = 25 * 1024 * 1024   # Cloud Run refuses requests over 32 MB
MAX_SIDE = 1400
LETTERS = 'ABCDEF'

# key, heading, column width, how to fill it in
COLUMNS = [
    ('syllabus', 'Syllabus', 11, '8-4-4 or CBC'),
    ('grade', 'Class', 11, 'For example Form 4 or Grade 9'),
    ('topic', 'Topic', 28, 'Spelled as on the "Topics" sheet'),
    ('level', 'Level', 8, 'The level number. Left blank, the question is used in exams but not in practice'),
    ('level_title', 'New level title', 24, 'Only when the topic does not have this level yet: the upload creates it'),
    ('kind', 'Type', 17, 'Multiple choice or Number'),
    ('stem', 'Question', 60, 'Write maths between dollar signs, for example $x^2 + 3x$. Write \\$ for a real dollar sign'),
    ('a', 'Option A', 18, 'Multiple choice only: 2 to 6 options'),
    ('b', 'Option B', 18, ''), ('c', 'Option C', 18, ''), ('d', 'Option D', 18, ''),
    ('e', 'Option E', 12, 'Usually blank'), ('f', 'Option F', 12, 'Usually blank'),
    ('answer', 'Answer', 12, 'Multiple choice: the letter. Number: only the number, such as 12, -0.5 or 2/3, without units'),
    ('tolerance', 'Allowed difference', 12, 'Number only: 0.1 also accepts answers up to 0.1 away. Blank means exact'),
    ('explanation', 'Working', 60, 'The worked solution learners see after answering'),
    ('hint', 'Hint', 30, 'Optional, up to 300 letters'),
    ('difficulty', 'Difficulty', 10, '1 (easy) to 5 (hard). Blank means 2'),
    ('thinking', 'Thinking', 12, 'Recall, Understand, Apply or Analyse. Blank lets the site choose'),
    ('diagram', 'Diagram file', 20, 'The name of the picture you upload with this file, for example circle-1.png'),
    ('source', 'Source', 18, 'Teacher, AI, KCSE, KCPE, KJSEA or Other. Blank means Teacher'),
    ('year', 'Exam year', 10, 'Past papers only'), ('paper', 'Paper', 10, 'Past papers only, for example Paper 1'),
    ('number', 'Question number', 12, 'Past papers only'),
    ('note', 'Note for reviewer', 34, 'Anything the teacher should check. Learners never see it'),
]
KINDS = {'multiple choice': 'mcq', 'mcq': 'mcq', 'number': 'numeric', 'numeric': 'numeric'}
SOURCES = {'teacher': 'teacher', 'ai': 'ai', 'kcse': 'kcse', 'kcpe': 'kcpe', 'kjsea': 'kjsea', 'other': 'other'}
_NEEDS_PICTURE = re.compile(r'\b(diagram|figure|graph|sketch|drawing|picture)\b', re.I)


class ImportProblem(Exception):
    """The whole file can't be used. The message is shown to the person uploading."""


@dataclass
class Row:
    number: int
    question: Question = None
    diagram: str = ''            # the matching uploaded file's name
    new_level: tuple = None      # (order, title) if the upload would create it
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    duplicate: bool = False

    @property
    def ready(self):
        return not self.errors and not self.duplicate


@dataclass
class Result:
    rows: list
    pictures: dict
    unused: list

    @property
    def ready(self):
        return [r for r in self.rows if r.ready]

    @property
    def broken(self):
        return [r for r in self.rows if r.errors]

    @property
    def duplicates(self):
        return [r for r in self.rows if r.duplicate and not r.errors]


def _norm(text):
    return re.sub(r'\s+', ' ', str(text or '')).strip().casefold()


def _text(value):
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'TRUE' if value else 'FALSE'
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    return str(value).replace('\r\n', '\n').strip()


# ---------------------------------------------------------------- reading the files

def _cells(sheet):
    """Lists of cell values, one per line of the sheet."""
    name = (sheet.name or '').lower()
    if sheet.size > MAX_FILE:
        raise ImportProblem('The question file is over 5 MB. Split it into smaller files.')
    data = sheet.read()
    if name.endswith('.csv'):
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = data.decode('cp1252', errors='replace')
        first = text.split('\n', 1)[0]
        try:
            yield from csv.reader(io.StringIO(text, newline=''), delimiter=';' if first.count(';') > first.count(',') else ',')
        except csv.Error:
            raise ImportProblem('This CSV file could not be read. Save it as an Excel file (.xlsx) and try again.')
    elif name.endswith('.xlsx'):
        import openpyxl
        try:
            book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            page = book['Questions'] if 'Questions' in book.sheetnames else book.worksheets[0]
            rows = page.iter_rows(values_only=True)
            for row in rows:
                yield list(row)
        except ImportProblem:
            raise
        except Exception:  # damaged files fail in many different ways
            raise ImportProblem('This Excel file could not be opened. Save it again as .xlsx and try again.')
    else:
        raise ImportProblem('Choose an Excel file (.xlsx) or a CSV file (.csv).')


def _read(sheet):
    """[(row number, {column key: value})], leaving out empty rows."""
    lines = _cells(sheet)
    known = {_norm(heading): key for key, heading, _, _ in COLUMNS}
    keys = [known.get(_norm(h)) for h in next(lines, [])]
    missing = [h for k, h, _, _ in COLUMNS
               if k in ('syllabus', 'grade', 'topic', 'kind', 'stem', 'answer', 'explanation') and k not in keys]
    if missing:
        raise ImportProblem(f'These columns are missing from the first row: {", ".join(missing)}. '
                            'Use the headings from the template.')
    out = []
    for number, line in enumerate(lines, 2):
        values = {k: v for k, v in zip(keys, line) if k}
        if not any(_text(v) for v in values.values()):
            continue
        out.append((number, values))
        if len(out) > MAX_ROWS:
            raise ImportProblem(f'Upload up to {MAX_ROWS} questions at a time. Split the file into smaller ones.')
    if not out:
        raise ImportProblem('There are no questions in this file.')
    return out


def _picture(upload):
    """A diagram as a clean PNG, no bigger than a screen needs."""
    if upload.size > MAX_FILE:
        raise ValueError('is over 5 MB')
    try:
        img = Image.open(upload, formats=['PNG', 'JPEG', 'WEBP'])
        if img.width * img.height > 40_000_000:
            raise ValueError('has too many pixels')
        img = ImageOps.exif_transpose(img).convert('RGBA')
    except ValueError:
        raise
    except Exception:
        raise ValueError('is not a PNG, JPG or WebP picture')
    img.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    img = Image.alpha_composite(Image.new('RGBA', img.size, 'white'), img).convert('RGB')
    out = io.BytesIO()
    img.save(out, 'PNG', optimize=True)
    return out.getvalue()


# ---------------------------------------------------------------- checking

def _fingerprint(q):
    options = tuple(_norm(c) for c in q.choices) if q.kind == Question.Kind.MCQ else ()
    return (q.topic_id, _norm(q.stem), options, _norm(q.answer))


def _saved_picture(q):
    if not q.diagram:
        return b''
    try:
        with q.diagram.open('rb') as f:
            return f.read()
    except OSError:
        return None


def _number(value, label, row, whole=False, low=None, high=None):
    text = _text(value)
    if not text:
        return None
    try:
        n = float(text)
        if not math.isfinite(n) or (whole and not n.is_integer()) or (low is not None and n < low) or (
                high is not None and n > high):
            raise ValueError
    except ValueError:
        between = f' from {low} to {high}' if high is not None else ''
        row.errors.append(f'{label} must be a {"whole " if whole else ""}number{between}, not "{text}".')
        return None
    return int(n) if whole else n


def _check_row(row, v, topics, names, files):
    get = lambda key: _text(v.get(key))
    for key, heading, _, _ in COLUMNS:
        if isinstance(v.get(key), (datetime.date, datetime.time)):
            row.errors.append(f'Excel changed "{heading}" into a date. Format that cell as Text and type it again.')
    if row.errors:
        return

    # where it belongs
    syllabus, grade, topic = _norm(get('syllabus')), _norm(get('grade')), None
    if (syllabus, grade) not in names:
        row.errors.append(f'No class called "{get("syllabus")} {get("grade")}". Check the Syllabus and Class.')
    else:
        found = topics.get((syllabus, grade, _norm(get('topic'))), [])
        if len(found) == 1:
            topic = found[0]
        elif found:
            row.errors.append(f'{get("grade")} has more than one topic called "{get("topic")}".')
        else:
            options = names[syllabus, grade]
            close = difflib.get_close_matches(_norm(get('topic')), list(options), 1, 0.6)
            row.errors.append(f'{get("grade")} has no topic called "{get("topic")}".'
                              + (f' Did you mean "{options[close[0]]}"?' if close else ''))

    q = Question(topic=topic, status=Question.Status.DRAFT, stem=get('stem'), explanation=get('explanation'),
                 hint=get('hint'), review_note=get('note'), paper=get('paper'), question_number=get('number'))
    row.question = q
    if not q.stem:
        row.errors.append('The question is empty.')
    if not q.explanation:
        row.errors.append('The working is empty.')
    for value, label, limit in ((q.hint, 'hint', 300), (q.paper, 'paper', 20), (q.question_number, 'question number', 20)):
        if len(value) > limit:
            row.errors.append(f'The {label} is longer than {limit} letters.')

    # level
    level = _number(v.get('level'), 'Level', row, whole=True, low=1, high=50)
    if topic and level:
        q.step = next((s for s in topic.steps.all() if s.order == level), None)
        if q.step is None:
            if not get('level_title'):
                row.errors.append(f'"{topic.name}" has no level {level}. Fill in "New level title" to create it.')
            elif len(get('level_title')) > 120:
                row.errors.append('The level title is longer than 120 letters.')
            else:
                row.new_level = (level, get('level_title'))
    elif topic and not get('level'):
        row.warnings.append('No level, so it can appear in exams but not in practice.')

    # answer
    kind = KINDS.get(_norm(get('kind')))
    options = [get(k) for k in 'abcdef']
    answer = get('answer')
    if kind is None:
        row.errors.append(f'Type must be Multiple choice or Number, not "{get("kind")}".')
    elif kind == 'mcq':
        q.kind = Question.Kind.MCQ
        while options and not options[-1]:
            options.pop()
        q.choices = options
        letter = answer.upper().strip('(). ')
        if len(options) < 2:
            row.errors.append('A multiple-choice question needs at least 2 options.')
        elif '' in options:
            row.errors.append(f'Option {LETTERS[options.index("")]} is empty.')
        elif len(set(options)) < len(options):
            row.errors.append('Two options are the same.')
        if len(letter) != 1 or letter not in LETTERS[:len(options)]:
            row.errors.append(f'Answer must be the letter of the right option, not "{answer}".')
        else:
            q.correct_index = LETTERS.index(letter)
    else:
        q.kind = Question.Kind.NUMERIC
        q.answer = answer
        if any(options):
            row.errors.append('A Number question should not have options. Clear them, or change the type.')
        try:
            # "2 1/2" would be read as 21/2, so mixed numbers are refused
            if len(answer) > 60 or re.search(r'\d\s+\d', answer) or not math.isfinite(engine._number(answer)):
                raise ValueError
        except (ValueError, ZeroDivisionError, OverflowError):
            row.errors.append(f'Answer must be only a number, such as 12, -0.5 or 5/2, not "{answer}".')
        q.tolerance = _number(v.get('tolerance'), 'Allowed difference', row, low=0) or 0

    for label, text in [('question', q.stem), ('working', q.explanation), ('hint', q.hint)] + [
            (f'option {LETTERS[i]}', o) for i, o in enumerate(q.choices)]:
        if text.replace('\\$', '').count('$') % 2:
            row.errors.append(f'The {label} has a $ without a partner. Maths needs one on each side.')

    # the rest
    q.difficulty = _number(v.get('difficulty'), 'Difficulty', row, whole=True, low=1, high=5) or 2
    q.exam_year = _number(v.get('year'), 'Exam year', row, whole=True, low=1950, high=2100)
    level_name = _norm(get('thinking'))
    if level_name and level_name not in thinking.LEVELS:
        row.errors.append('Thinking must be Recall, Understand, Apply or Analyse.')
    q.thinking_level = level_name if level_name in thinking.LEVELS else thinking.guess(
        q.stem, q.difficulty, topic.subject.slug if topic else 'mathematics')
    q.source = SOURCES.get(_norm(get('source')) or 'teacher', '')
    if not q.source:
        row.errors.append(f'Source must be Teacher, AI, KCSE, KCPE, KJSEA or Other, not "{get("source")}".')

    # diagram
    wanted = get('diagram')
    if wanted:
        row.diagram = files.get(_norm(wanted), '')
        if not row.diagram:
            row.errors.append(f'The picture "{wanted}" was not uploaded. Choose it with the other diagrams.')
    elif _NEEDS_PICTURE.search(re.sub(r'\$[^$]*\$', '', q.stem)):
        row.warnings.append('It mentions a diagram or graph, but no picture is named.')


def check(sheet, pictures=()):
    """Read the file and pictures and report on every row. Saves nothing."""
    pictures = list(pictures)
    if len(pictures) > MAX_PICTURES:
        raise ImportProblem(f'Upload up to {MAX_PICTURES} diagrams at a time.')
    if sheet.size + sum(p.size for p in pictures) > MAX_TOTAL:
        raise ImportProblem('The files add up to more than 25 MB. Upload them in smaller groups.')
    lines = _read(sheet)

    files, clean, bad = {}, {}, {}
    for p in pictures:
        if _norm(p.name) in files:
            raise ImportProblem(f'Two pictures are called "{p.name}". Give each one its own name.')
        files[_norm(p.name)] = p.name
        try:
            clean[p.name] = _picture(p)
        except ValueError as e:
            bad[p.name] = str(e)

    topics, names = {}, {}
    for c in Curriculum.objects.prefetch_related('grades'):
        for g in c.grades.all():
            for label in (c.short_name, c.name):
                names[_norm(label), _norm(g.name)] = {}
    for t in Topic.objects.select_related('curriculum', 'grade', 'subject').prefetch_related('steps'):
        for label in {_norm(t.curriculum.short_name), _norm(t.curriculum.name)}:
            topics.setdefault((label, _norm(t.grade.name), _norm(t.name)), []).append(t)
            names.setdefault((label, _norm(t.grade.name)), {})[_norm(t.name)] = t.name

    rows = []
    for number, values in lines:
        row = Row(number)
        _check_row(row, values, topics, names, files)
        if row.diagram in bad:
            row.errors.append(f'The picture "{row.diagram}" {bad[row.diagram]}.')
        rows.append(row)

    # questions already on the site, or twice in this file
    ids = {r.question.topic_id for r in rows if r.question and r.question.topic_id}
    saved, seen = {}, set()
    for q in Question.objects.filter(topic_id__in=ids):
        saved.setdefault(_fingerprint(q), []).append(q)
    for row in rows:
        if row.errors:
            continue
        # two questions may both say "Find x" about different diagrams, so the picture counts too
        key, picture = _fingerprint(row.question), clean.get(row.diagram, b'')
        row.duplicate = (key, picture) in seen or any(_saved_picture(q) == picture for q in saved.get(key, []))
        seen.add((key, picture))

    # new levels must follow on from the ones the topic has
    planned = {}
    for row in rows:
        if row.ready and row.new_level:
            planned.setdefault(row.question.topic_id, {}).setdefault(row.new_level[0], row.new_level[1])
    for row in rows:
        if not (row.ready and row.new_level):
            continue
        order, title = row.new_level
        levels = planned[row.question.topic_id]
        have = {s.order for s in row.question.topic.steps.all()} | set(levels)
        gap = next((n for n in range(1, order) if n not in have), None)
        if gap:
            row.errors.append(f'Level {order} can\'t be created before level {gap}.')
        elif levels[order] != title:
            row.warnings.append(f'Level {order} will be called "{levels[order]}", as in an earlier row.')
            row.new_level = (order, levels[order])

    used = {r.diagram for r in rows}
    return Result(rows, clean, [p.name for p in pictures if p.name not in used])


@transaction.atomic
def save(result):
    """Save the good rows as drafts. Returns how many were saved."""
    for row in result.ready:
        q = row.question
        if row.new_level:
            q.step, _ = Step.objects.get_or_create(topic=q.topic, order=row.new_level[0],
                                                   defaults={'title': row.new_level[1]})
        if row.diagram:
            q.diagram.save('diagram.png', ContentFile(result.pictures[row.diagram]), save=False)
        q.save()
    return len(result.ready)


# ---------------------------------------------------------------- the template

EXAMPLES = [
    {'syllabus': '8-4-4', 'grade': 'Form 2', 'topic': 'Indices and Logarithms', 'level': '1', 'kind': 'Multiple choice',
     'stem': 'Simplify $2^3 \\times 2^4$.', 'a': '$2^7$', 'b': '$2^{12}$', 'c': '$4^7$', 'd': '$4^{12}$', 'answer': 'A',
     'explanation': 'The bases are the same, so add the powers: $2^{3+4} = 2^7$.', 'hint': 'What happens to the powers when you multiply?',
     'difficulty': '1', 'thinking': 'Apply', 'source': 'Teacher'},
    {'syllabus': '8-4-4', 'grade': 'Form 4', 'topic': 'Differentiation', 'level': '1', 'level_title': 'Gradient of a curve',
     'kind': 'Number', 'stem': 'The diagram shows the curve $y = x^2$. Find its gradient at $x = 3$.', 'answer': '6',
     'explanation': '$\\dfrac{dy}{dx} = 2x$, so at $x = 3$ the gradient is $2 \\times 3 = 6$.',
     'difficulty': '2', 'diagram': 'curve-1.png', 'source': 'Teacher', 'note': 'Check the scale on the diagram'},
]


def workbook(rows=()):
    """The Excel template as bytes, with today's topics and levels. `rows` (dicts) fills it in."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    head, fill = Font(bold=True, color='FFFFFF'), PatternFill('solid', fgColor='101D4D')
    wrap = Alignment(wrap_text=True, vertical='top')

    def heading(page, titles, widths):
        page.append(titles)
        for i, width in enumerate(widths, 1):
            cell = page.cell(1, i)
            cell.font, cell.fill, cell.alignment = head, fill, Alignment(wrap_text=True, vertical='center')
            page.column_dimensions[get_column_letter(i)].width = width
        page.freeze_panes = 'A2'

    book = openpyxl.Workbook()
    titles, widths = [c[1] for c in COLUMNS], [c[2] for c in COLUMNS]
    for name, content, length in (('Questions', list(rows), MAX_ROWS + 1), ('Examples', EXAMPLES, len(EXAMPLES) + 1)):
        page = book.active if name == 'Questions' else book.create_sheet(name)
        page.title = name
        heading(page, titles, widths)
        for r in range(2, length + 1):
            values = content[r - 2] if r - 2 < len(content) else {}
            for i, (key, *_) in enumerate(COLUMNS, 1):
                cell = page.cell(r, i)
                cell.number_format, cell.alignment = '@', wrap   # text, so 2/3 never becomes a date
                if values.get(key) not in (None, ''):
                    cell.value = str(values[key])
                    cell.data_type = 's'                          # never a formula
    page = book['Questions']
    column = {key: get_column_letter(i) for i, (key, *_) in enumerate(COLUMNS, 1)}
    for key, choices in (('syllabus', Curriculum.objects.values_list('short_name', flat=True)),
                         ('kind', ['Multiple choice', 'Number']), ('difficulty', '12345'),
                         ('thinking', thinking.LABELS.values()),
                         ('source', ['Teacher', 'AI', 'KCSE', 'KCPE', 'KJSEA', 'Other'])):
        rule = DataValidation(type='list', formula1=f'"{",".join(choices)}"', allow_blank=True)
        page.add_data_validation(rule)
        rule.add(f'{column[key]}2:{column[key]}{MAX_ROWS + 1}')

    page = book.create_sheet('Topics')
    heading(page, ['Syllabus', 'Class', 'Topic', 'Levels it has now'], [11, 11, 40, 90])
    for t in Topic.objects.select_related('curriculum', 'grade').prefetch_related('steps').order_by(
            'curriculum__order', 'grade__order', 'order'):
        page.append([t.curriculum.short_name, t.grade.name, t.name,
                     '; '.join(f'{s.order}. {s.title}' for s in t.steps.all()) or 'None yet'])
    page = book.create_sheet('How to fill it in')
    heading(page, ['Column', 'What to write'], [22, 100])
    for _, title, _, tip in COLUMNS:
        if tip:
            page.append([title, tip])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
