"""Thinking levels: what kind of thinking a question asks for.

    recall      remember a fact, rule or definition
    understand  explain, rewrite or simplify something
    apply       use a method to solve a familiar problem
    analyse     reason through several steps or an unfamiliar problem

`guess()` drafts a level from the question's wording and difficulty, so a new
question always has one. They are drafts: an admin can change any of them on
the review page or in the admin.
"""
import re

RECALL, UNDERSTAND, APPLY, ANALYSE = 'recall', 'understand', 'apply', 'analyse'
LEVELS = [RECALL, UNDERSTAND, APPLY, ANALYSE]
LABELS = {RECALL: 'Recall', UNDERSTAND: 'Understand', APPLY: 'Apply', ANALYSE: 'Analyse'}
CHOICES = [(level, LABELS[level]) for level in LEVELS]

_ANALYSE = re.compile(r'\b(prove|show that|hence|deduce|justify|compare|how many ways|greatest|least possible|'
                      r'maximum|minimum|which is (?:greater|larger|smaller)|given that)\b')
_RECALL = re.compile(r'\b(define|definition|state|name|list|what is meant|who|when|where|which of the following is|'
                     r'identify|what is the name|the term)\b')
_UNDERSTAND = re.compile(r'\b(simplify|express|write|convert|expand|factori[sz]e|rewrite|describe|explain|'
                         r'interpret|estimate|round|equivalent|why|reason|importance|effect|result)\b')
_APPLY = re.compile(r'\b(solve|find|calculate|evaluate|work out|determine|compute|how (?:much|many|long|far))\b')


def guess(stem, difficulty=2, subject='mathematics'):
    """A draft thinking level for a question."""
    text = re.sub(r'\$[^$]*\$', ' x ', (stem or '').lower())  # ignore the maths itself
    difficulty = int(difficulty or 2)
    if subject != 'mathematics':
        if _ANALYSE.search(text) or difficulty >= 4:
            return ANALYSE
        if _UNDERSTAND.search(text) or difficulty == 3:
            return UNDERSTAND
        return RECALL
    if _ANALYSE.search(text) or difficulty >= 5:
        return ANALYSE
    if _RECALL.search(text) and difficulty <= 2:
        return RECALL
    if _UNDERSTAND.search(text) and difficulty <= 3:
        return UNDERSTAND
    if _APPLY.search(text):
        # a long word problem at the hard end is more than a routine method
        return ANALYSE if difficulty >= 4 and len(text) > 160 else APPLY
    return {1: RECALL, 2: UNDERSTAND, 3: APPLY}.get(difficulty, ANALYSE)
