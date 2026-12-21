"""Kenya secondary mathematics topic lists.

8-4-4: KCSE Mathematics, topic order as taught in Forms 1-4.
CBC:   Junior School Mathematics (Grades 7-9), grouped by strand.

Check both against the current KICD curriculum designs before launch; topics are
plain data and can be edited in the Django admin at any time.
"""

CURRICULA = [
    {
        'code': 'ke-844', 'name': 'Kenya 8-4-4 (KCSE)', 'short_name': '8-4-4', 'order': 1,
        'description': 'Secondary school, Form 1 to Form 4, examined by KCSE.',
        'grades': [('form-1', 'Form 1'), ('form-2', 'Form 2'), ('form-3', 'Form 3'), ('form-4', 'Form 4')],
    },
    {
        'code': 'ke-cbc', 'name': 'Kenya CBC', 'short_name': 'CBC', 'order': 2,
        'description': 'Competency Based Curriculum. Junior School, Grade 7 to Grade 9.',
        'grades': [('grade-7', 'Grade 7'), ('grade-8', 'Grade 8'), ('grade-9', 'Grade 9')],
    },
]

MATHS_844 = {
    'form-1': [
        'Natural Numbers', 'Factors', 'Divisibility Tests',
        'Greatest Common Divisor and Least Common Multiple', 'Integers', 'Fractions', 'Decimals',
        'Squares and Square Roots', 'Algebraic Expressions', 'Rates, Ratio, Proportion and Percentages',
        'Length', 'Area', 'Volume and Capacity', 'Mass, Weight and Density', 'Time', 'Linear Equations',
        'Commercial Arithmetic I', 'Coordinates and Graphs', 'Angles and Plane Figures',
        'Geometrical Constructions', 'Scale Drawing', 'Common Solids',
    ],
    'form-2': [
        'Cubes and Cube Roots', 'Reciprocals', 'Indices and Logarithms',
        'Gradient and Equations of Straight Lines', 'Reflection and Congruence', 'Rotation',
        'Similarity and Enlargement', "Pythagoras' Theorem", 'Trigonometry I', 'Area of a Triangle',
        'Area of Quadrilaterals and Other Polygons', 'Area of Part of a Circle', 'Surface Area of Solids',
        'Volume of Solids', 'Quadratic Expressions and Equations I', 'Linear Inequalities',
        'Linear Motion', 'Statistics I', 'Angle Properties of a Circle', 'Vectors I',
    ],
    'form-3': [
        'Quadratic Expressions and Equations II', 'Approximations and Errors', 'Trigonometry II',
        'Surds', 'Further Logarithms', 'Commercial Arithmetic II', 'Circles: Chords and Tangents',
        'Matrices', 'Formulae and Variations', 'Sequences and Series', 'Vectors II',
        'Binomial Expansion', 'Probability', 'Compound Proportions and Rates of Work',
        'Graphical Methods',
    ],
    'form-4': [
        'Matrices and Transformations', 'Statistics II', 'Loci', 'Trigonometry III',
        'Three-Dimensional Geometry', 'Latitudes and Longitudes', 'Linear Programming',
        'Differentiation', 'Area Approximations', 'Integration',
    ],
}

# grade -> [(strand, [sub-strands])]
MATHS_CBC = {
    'grade-7': [
        ('Numbers', ['Whole Numbers', 'Factors', 'Fractions', 'Decimals', 'Squares and Square Roots']),
        ('Algebra', ['Algebraic Expressions', 'Linear Equations', 'Linear Inequalities']),
        ('Measurements', ['Pythagorean Relationship', 'Length', 'Area', 'Volume and Capacity',
                          'Time, Distance and Speed', 'Temperature', 'Money']),
        ('Geometry', ['Angles', 'Geometrical Constructions']),
        ('Data Handling and Probability', ['Data Handling']),
    ],
    'grade-8': [
        ('Numbers', ['Integers', 'Fractions', 'Decimals', 'Squares and Square Roots',
                     'Rates, Ratio, Proportions and Percentages']),
        ('Algebra', ['Algebraic Expressions', 'Linear Equations', 'Linear Inequalities']),
        ('Measurements', ['Circles', 'Area', 'Volume and Capacity', 'Time, Distance and Speed', 'Money']),
        ('Geometry', ['Geometrical Constructions', 'Coordinates and Graphs', 'Scale Drawing',
                      'Common Solids']),
        ('Data Handling and Probability', ['Data Interpretation', 'Probability']),
    ],
    'grade-9': [
        ('Numbers', ['Integers', 'Cubes and Cube Roots', 'Indices and Logarithms',
                     'Compound Proportions and Rates of Work']),
        ('Algebra', ['Matrices', 'Equations of Straight Lines', 'Linear Inequalities']),
        ('Measurements', ['Area', 'Volume of Solids', 'Mass, Volume, Weight and Density',
                          'Time, Distance and Speed', 'Money']),
        ('Geometry', ['Coordinates and Graphs', 'Scale Drawing', 'Similarity and Enlargement',
                      'Trigonometry']),
        ('Data Handling and Probability', ['Data Interpretation', 'Probability']),
    ],
}

# 8-4-4 History and Government, by form. Form 1 first; later forms will follow.
HISTORY_844 = {
    'form-1': [
        'Introduction to History and Government', 'Origin and Early Development of Human Beings',
        'Development of Agriculture', 'People and Population of Kenya up to the 19th Century',
        'Socio-economic and Political Organisation of Kenyan Communities in the 19th Century',
        'Contacts between East Africa and the Outside World up to the 19th Century',
        'Citizenship', 'National Integration', 'Constitution and Constitution Making',
    ],
}
