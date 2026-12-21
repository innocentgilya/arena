"""KCSE-style grades for finished exams, and the XP bonus each grade earns.

Only exams of MIN_QUESTIONS or more get a grade, so a 3-question quiz can't farm an A.
"""
MIN_QUESTIONS = 10

# (lowest %, grade, KCSE points, bonus XP)
SCALE = [
    (80, 'A', 12, 60), (75, 'A-', 11, 50), (70, 'B+', 10, 40), (65, 'B', 9, 30), (60, 'B-', 8, 25),
    (55, 'C+', 7, 20), (50, 'C', 6, 15), (45, 'C-', 5, 10), (40, 'D+', 4, 5), (35, 'D', 3, 5),
    (30, 'D-', 2, 5), (0, 'E', 1, 0),
]
LETTERS = [g for _, g, _, _ in SCALE]
POINTS = {g: p for _, g, p, _ in SCALE}
BONUS = {g: b for _, g, _, b in SCALE}
# Colours for the grade badges (text stays dark or white for contrast)
COLOURS = {'A': '#7c3aed', 'B': '#0d9488', 'C': '#2563eb', 'D': '#ea580c', 'E': '#64748b'}


def grade_for(score, total):
    """The grade for a score, or '' when the exam is too short to grade."""
    if total < MIN_QUESTIONS:
        return ''
    pct = 100 * score / total
    return next(g for low, g, _, _ in SCALE if pct >= low)


def info(grade):
    if not grade:
        return None
    return {'grade': grade, 'points': POINTS[grade], 'bonus': BONUS[grade], 'colour': COLOURS[grade[0]]}
