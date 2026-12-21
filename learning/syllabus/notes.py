"""Short notes shown before each topic and level ("Before you start").

Keyed by topic name, as in the syllabus path files. 'intro' is the topic overview; 'levels'
has one entry per level, in order. AI drafts: read them in the admin before learners rely on them.

Format (see web/templatetags/notes.py):
  ## Heading            - list item          > worked example (consecutive lines join one box)
  ! key rule (box)      **bold**             maths in $...$
"""

NOTES = {
    # ------------------------------------------------------------------ Form 2
    'Indices and Logarithms': {
        'intro': r'''An **index** (or power) tells you how many times a number is multiplied by itself. In $2^5$, 2 is the **base** and 5 is the **index**: $2^5 = 2 \times 2 \times 2 \times 2 \times 2 = 32$.
A **logarithm** asks the opposite question: which power do I need? Because $2^5 = 32$, we say $\log_2 32 = 5$.
This topic starts with the laws of indices, uses them to solve equations, and ends with what a logarithm is.''',
        'levels': [
            r'''## The three laws
! $a^m \times a^n = a^{m+n}$ (multiplying: add the indices)
! $a^m \div a^n = a^{m-n}$ (dividing: subtract the indices)
! $(a^m)^n = a^{mn}$ (power of a power: multiply the indices)
The laws only work when the **bases are the same**.
> $3^4 \times 3^2 = 3^{4+2} = 3^6$
> $x^7 \div x^3 = x^{7-3} = x^4$
> $(2a^3)^2 = 2^2 \times a^{3 \times 2} = 4a^6$
## Watch out
- $2^3 \times 2^4 = 2^7$, not $4^7$: the base stays the same.
- In $(2a^3)^2$, square the number as well as the letter.''',
            r'''## Three more rules
! $a^0 = 1$ for any $a \neq 0$
! $a^{-n} = \dfrac{1}{a^n}$
! $a^{\frac{1}{n}} = \sqrt[n]{a}$ and $a^{\frac{m}{n}} = \left(\sqrt[n]{a}\right)^m$
> $5^0 = 1$
> $2^{-3} = \frac{1}{2^3} = \frac{1}{8}$
> $27^{\frac{2}{3}} = \left(\sqrt[3]{27}\right)^2 = 3^2 = 9$
> $\left(\frac{4}{9}\right)^{-\frac{1}{2}} = \left(\frac{9}{4}\right)^{\frac{1}{2}} = \frac{3}{2}$
## Tips
- With a fractional index, take the root first: the numbers stay small.
- A negative index does not make the answer negative: $2^{-3}$ is positive.''',
            r'''When the unknown is in the index, write both sides as powers of the **same base**, then make the indices equal.
! If $a^x = a^y$, then $x = y$.
> Solve $2^x = 32$: $32 = 2^5$, so $x = 5$.
> Solve $9^x = 27$: $3^{2x} = 3^3$, so $2x = 3$ and $x = \frac{3}{2}$.
> Solve $4^{x+1} = 8$: $2^{2(x+1)} = 2^3$, so $2x + 2 = 3$ and $x = \frac{1}{2}$.
## Powers worth knowing
- Powers of 2: 2, 4, 8, 16, 32, 64, 128
- Powers of 3: 3, 9, 27, 81, 243
- Powers of 5: 5, 25, 125, 625''',
            r'''A logarithm is an index. These two statements say the same thing:
! $a^x = y \iff \log_a y = x$
Read $\log_2 8$ as "the power of 2 that gives 8". Since $2^3 = 8$, $\log_2 8 = 3$.
> $10^2 = 100$, so $\log_{10} 100 = 2$
> $\log_3 81 = 4$ because $3^4 = 81$
> $\log_5 1 = 0$ because $5^0 = 1$
## Base 10
Logarithms to base 10 are written $\log x$, with no small number. For example $\log 1000 = 3$ and $\log 0.01 = -2$.
- $\log_a a = 1$ and $\log_a 1 = 0$ for any base $a$.''',
        ],
    },
    # ------------------------------------------------------------------ Form 3
    'Further Logarithms': {
        'intro': r'''A logarithm is an index: $\log_a y = x$ means $a^x = y$. So the laws of logarithms come straight from the laws of indices.
In this topic you will use the laws to combine and split logarithms, then to solve equations.''',
        'levels': [
            r'''## The laws of logarithms
! $\log_a (mn) = \log_a m + \log_a n$ (product law)
! $\log_a \left(\dfrac{m}{n}\right) = \log_a m - \log_a n$ (quotient law)
! $\log_a (m^k) = k \log_a m$ (power law)
They match the laws of indices: multiplying adds, dividing subtracts, and powers multiply.
> $\log 2 + \log 5 = \log 10 = 1$
> $\log_3 54 - \log_3 2 = \log_3 27 = 3$
> $2\log 5 + \log 4 = \log 25 + \log 4 = \log 100 = 2$
## Watch out
- $\log(m + n)$ is **not** $\log m + \log n$.
- Use the power law first, then the product and quotient laws.''',
            r'''## Method
- Use the laws to get a single logarithm on each side, or one logarithm equal to a number.
- Then compare the insides, or switch to index form.
- **Check** every answer: you can only take the logarithm of a positive number.
! If $\log_a m = \log_a n$, then $m = n$.
> Solve $\log_2 x + \log_2 4 = 5$: $\log_2 4x = 5$, so $4x = 2^5 = 32$ and $x = 8$.
> Solve $\log x + \log(x - 3) = 1$: $x(x - 3) = 10$, so $x^2 - 3x - 10 = 0$ and $x = 5$ or $x = -2$.
> Reject $x = -2$, because $\log(-2)$ does not exist. So $x = 5$.''',
        ],
    },
    # ------------------------------------------------------------------ Form 1
    'Algebraic Expressions': {
        'intro': r'''Algebra uses letters to stand for numbers. In this topic you will tidy up expressions, put numbers into them, add and remove brackets, and work with fractions that contain letters.
These skills are used in almost every other maths topic, so take your time here.''',
        'levels': [
            r'''**Like terms** have exactly the same letters with the same powers. Only like terms can be added or subtracted.
- $3x$ and $5x$ are like terms. $3x$ and $3x^2$ are not.
- $ab$ and $ba$ are like terms: order doesn't matter in multiplication.
> $4a + 3b - a + 2b = 3a + 5b$
**Substitution** means replacing each letter with its value. Put negative numbers in brackets.
> If $x = 3$ and $y = -2$: $2x^2 - y = 2(3)^2 - (-2) = 18 + 2 = 20$
## Watch out
- $2x^2$ means $2 \times x^2$, not $(2x)^2$.''',
            r'''**Expanding** removes brackets: multiply every term inside by the term outside.
! $a(b + c) = ab + ac$
> $3(2x - 5) = 6x - 15$
> $-2(x - 4) = -2x + 8$ (a negative outside changes the signs inside)
**Factorising** is the reverse: find the highest common factor (HCF) and take it outside the bracket.
> $6x + 9 = 3(2x + 3)$
> $4a^2 - 10ab = 2a(2a - 5b)$
## Check
- Expand your answer. You should get back to where you started.''',
            r'''Algebraic fractions follow the same rules as number fractions.
- To add or subtract, use a common denominator.
- To simplify, factorise the top and bottom first, then cancel **common factors**.
> $\frac{x}{3} + \frac{x}{4} = \frac{4x}{12} + \frac{3x}{12} = \frac{7x}{12}$
> $\frac{2}{a} - \frac{1}{2a} = \frac{4}{2a} - \frac{1}{2a} = \frac{3}{2a}$
> $\frac{3x + 6}{x + 2} = \frac{3(x + 2)}{x + 2} = 3$
## Watch out
- In $\frac{x + 2}{2}$ you cannot cancel the 2s: the 2 on top is part of a sum, not a factor.''',
        ],
    },
    'Linear Equations': {
        'intro': r'''An equation says two things are equal. Solving it means finding the value of the letter that makes it true.
The golden rule: **whatever you do to one side, do to the other.** This topic goes from one-step equations to pairs of equations and word problems.''',
        'levels': [
            r'''Undo each operation in reverse order, doing the same to both sides.
> $x + 7 = 12$: subtract 7 from both sides, so $x = 5$.
> $3x - 4 = 11$: add 4 to get $3x = 15$, then divide by 3, so $x = 5$.
> $\frac{x}{4} = 6$: multiply both sides by 4, so $x = 24$.
## Check your answer
- Put it back into the equation: $3(5) - 4 = 11$, so $x = 5$ is right.''',
            r'''- **Brackets:** expand them first.
- **Fractions:** multiply every term by the lowest common multiple (LCM) of the denominators.
- Then collect the letters on one side and the numbers on the other.
> $2(x + 3) = 5x - 6$: $2x + 6 = 5x - 6$, so $12 = 3x$ and $x = 4$.
> $\frac{x}{2} + \frac{x}{3} = 10$: multiply by 6 to get $3x + 2x = 60$, so $x = 12$.
## Watch out
- When you clear fractions, multiply **every** term, including the ones without a fraction.''',
            r'''Two equations with two unknowns are solved together.
- **Elimination:** add or subtract the equations to remove one letter.
- **Substitution:** make one letter the subject, then put it into the other equation.
> $x + y = 10$ and $x - y = 4$. Add them: $2x = 14$, so $x = 7$ and $y = 3$.
## Word problems
Choose a letter for each unknown, write one equation for each fact, then solve.
> Two pens and a book cost Sh 140. One pen and a book cost Sh 110.
> Let a pen cost $p$ and a book $b$: $2p + b = 140$ and $p + b = 110$.
> Subtract: $p = 30$, so $b = 80$. A pen costs Sh 30 and a book Sh 80.''',
        ],
    },
    # ------------------------------------------------------------------ Form 2
    "Pythagoras' Theorem": {
        'intro': r'''In a right-angled triangle, the longest side is opposite the right angle. It is called the **hypotenuse**.
! $a^2 + b^2 = c^2$, where $c$ is the hypotenuse.
If you know any two sides, the theorem gives you the third.''',
        'levels': [
            r'''Square the two shorter sides, **add**, then take the square root.
> Sides 6 cm and 8 cm: $c^2 = 6^2 + 8^2 = 36 + 64 = 100$, so $c = 10$ cm.
## Pythagorean triples
These whole-number sets come up often: (3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), and multiples such as (6, 8, 10).
- The hypotenuse is always the longest side. If your answer is shorter than another side, check your working.''',
            r'''Square the hypotenuse and the side you know, **subtract**, then take the square root.
! $a^2 = c^2 - b^2$
> Hypotenuse 13 cm and one side 5 cm: $a^2 = 13^2 - 5^2 = 169 - 25 = 144$, so $a = 12$ cm.
## Watch out
- Add to find the hypotenuse. Subtract to find a shorter side.''',
            r'''Draw a sketch and mark the right angle first. Right angles hide in:
- a ladder against a wall, where the wall meets the ground
- a journey north and then east
- the diagonal of a rectangle or square
- the distance between two points on a grid
> A 10 m ladder leans against a wall with its foot 6 m from the wall. It reaches $\sqrt{10^2 - 6^2} = \sqrt{64} = 8$ m up the wall.
> From $(1, 2)$ to $(4, 6)$ is 3 across and 4 up, so the distance is $\sqrt{3^2 + 4^2} = 5$.''',
        ],
    },
    'Quadratic Expressions and Equations I': {
        'intro': r'''A quadratic expression has a squared term as its highest power, like $x^2 + 5x + 6$.
You will multiply out pairs of brackets, reverse that by factorising, and then use factorising to solve quadratic equations.''',
        'levels': [
            r'''Multiply each term in the first bracket by each term in the second.
! $(a + b)(c + d) = ac + ad + bc + bd$
> $(x + 3)(x + 2) = x^2 + 2x + 3x + 6 = x^2 + 5x + 6$
> $(x - 4)(x + 1) = x^2 + x - 4x - 4 = x^2 - 3x - 4$
## Special products
! $(a + b)^2 = a^2 + 2ab + b^2$
! $(a - b)^2 = a^2 - 2ab + b^2$
! $(a + b)(a - b) = a^2 - b^2$
- $(x + 3)^2$ is **not** $x^2 + 9$. Don't forget the middle term, $6x$.''',
            r'''For $x^2 + bx + c$, find two numbers that **multiply** to $c$ and **add** to $b$.
> $x^2 + 7x + 12$: 3 and 4 multiply to 12 and add to 7, so $(x + 3)(x + 4)$.
> $x^2 - x - 6$: $-3$ and $2$ multiply to $-6$ and add to $-1$, so $(x - 3)(x + 2)$.
For $ax^2 + bx + c$, find two numbers that multiply to $ac$ and add to $b$, split the middle term, then group.
> $2x^2 + 7x + 3$: $ac = 6$, and 6 and 1 add to 7.
> $2x^2 + 6x + x + 3 = 2x(x + 3) + 1(x + 3) = (2x + 1)(x + 3)$
- Difference of two squares: $x^2 - 9 = (x + 3)(x - 3)$.''',
            r'''- Rearrange so that one side is 0.
- Factorise.
- Set each bracket equal to 0. A quadratic usually has **two** answers.
! If $AB = 0$, then $A = 0$ or $B = 0$.
> $x^2 - 5x + 6 = 0$: $(x - 2)(x - 3) = 0$, so $x = 2$ or $x = 3$.
> $x^2 = 4x$: $x^2 - 4x = 0$, so $x(x - 4) = 0$ and $x = 0$ or $x = 4$.
## Watch out
- Don't divide both sides by $x$: you would lose the answer $x = 0$.''',
        ],
    },
    'Trigonometry I': {
        'intro': r'''Trigonometry links the angles of a right-angled triangle to the lengths of its sides.
Label the sides from the angle you are working with: **opposite** (across from the angle), **adjacent** (next to it) and **hypotenuse** (the longest side).''',
        'levels': [
            r'''! $\sin\theta = \dfrac{\text{opposite}}{\text{hypotenuse}}$
! $\cos\theta = \dfrac{\text{adjacent}}{\text{hypotenuse}}$
! $\tan\theta = \dfrac{\text{opposite}}{\text{adjacent}}$
Remember them with **SOH CAH TOA**.
> In a 3-4-5 triangle, for the angle opposite the side of 3: $\sin\theta = \frac{3}{5}$, $\cos\theta = \frac{4}{5}$ and $\tan\theta = \frac{3}{4}$.
- The opposite and adjacent sides swap when you use the other acute angle.''',
            r'''Learn these, or rebuild them from half a square (sides $1, 1, \sqrt{2}$) and half an equilateral triangle (sides $1, \sqrt{3}, 2$).
- $\sin 30^\circ = \frac{1}{2}$, $\cos 30^\circ = \frac{\sqrt{3}}{2}$, $\tan 30^\circ = \frac{1}{\sqrt{3}}$
- $\sin 45^\circ = \frac{1}{\sqrt{2}}$, $\cos 45^\circ = \frac{1}{\sqrt{2}}$, $\tan 45^\circ = 1$
- $\sin 60^\circ = \frac{\sqrt{3}}{2}$, $\cos 60^\circ = \frac{1}{2}$, $\tan 60^\circ = \sqrt{3}$
! $\sin\theta = \cos(90^\circ - \theta)$, so $\sin 30^\circ = \cos 60^\circ$.''',
            r'''- Label the sides from the angle.
- Pick the ratio that uses the side you know and the side you want.
- To find an angle, use the inverse: $\sin^{-1}$, $\cos^{-1}$ or $\tan^{-1}$ (or tables).
> Hypotenuse 10 cm and angle $30^\circ$: opposite $= 10 \sin 30^\circ = 10 \times \frac{1}{2} = 5$ cm.
> Opposite 7 m and adjacent 7 m: $\tan\theta = 1$, so $\theta = 45^\circ$.
## Elevation and depression
The **angle of elevation** is measured up from the horizontal. The **angle of depression** is measured down from the horizontal.
> A tree casts a 20 m shadow when the sun's angle of elevation is $45^\circ$. Its height is $20 \tan 45^\circ = 20$ m.''',
        ],
    },
    'Gradient and Equations of Straight Lines': {
        'intro': r'''The gradient measures how steep a line is. A positive gradient goes up from left to right; a negative gradient goes down.
Once you know the gradient and one point, you can write the line's equation.''',
        'levels': [
            r'''! $m = \dfrac{\text{change in } y}{\text{change in } x} = \dfrac{y_2 - y_1}{x_2 - x_1}$
> From $(1, 2)$ to $(4, 8)$: $m = \frac{8 - 2}{4 - 1} = \frac{6}{3} = 2$
> From $(0, 5)$ to $(2, 1)$: $m = \frac{1 - 5}{2 - 0} = -2$
- A horizontal line has gradient 0. A vertical line's gradient is undefined.
- Take the points in the same order on the top and the bottom.''',
            r'''! $y = mx + c$, where $m$ is the gradient and $c$ is where the line crosses the $y$-axis.
> $y = 3x - 2$ has gradient 3 and crosses the $y$-axis at $(0, -2)$.
To find the equation from the gradient and one point, put the point into $y = mx + c$ to find $c$.
> Gradient 2 through $(3, 7)$: $7 = 2(3) + c$, so $c = 1$ and $y = 2x + 1$.
- If the equation looks like $2y = 4x + 6$, divide by 2 first: $y = 2x + 3$, so $m = 2$.''',
            r'''! Parallel lines have **equal** gradients: $m_1 = m_2$.
! Perpendicular lines have gradients that multiply to $-1$: $m_1 \times m_2 = -1$.
To get a perpendicular gradient, flip the fraction and change the sign.
> A line perpendicular to $y = 2x + 5$ has gradient $-\frac{1}{2}$.
> The line parallel to $y = 3x - 1$ through $(0, 4)$ is $y = 3x + 4$.''',
        ],
    },
    # ------------------------------------------------------------------ Form 3
    'Probability': {
        'intro': r'''Probability measures how likely something is, on a scale from 0 (impossible) to 1 (certain).
Write probabilities as fractions, decimals or percentages. A probability can never be more than 1.''',
        'levels': [
            r'''! $P(\text{event}) = \dfrac{\text{favourable outcomes}}{\text{all equally likely outcomes}}$
> A bag has 3 red and 5 blue balls: $P(\text{red}) = \frac{3}{8}$.
> A fair die: $P(\text{even}) = \frac{3}{6} = \frac{1}{2}$.
! $P(\text{not } A) = 1 - P(A)$
> $P(\text{not red}) = 1 - \frac{3}{8} = \frac{5}{8}$''',
            r'''**Independent** events don't affect each other, like tossing a coin and rolling a die.
! $P(A \text{ and } B) = P(A) \times P(B)$ for independent events
! $P(A \text{ or } B) = P(A) + P(B)$ when $A$ and $B$ can't both happen
> Toss a coin and roll a die: $P(\text{head and } 6) = \frac{1}{2} \times \frac{1}{6} = \frac{1}{12}$.
When unsure, list every outcome in a table (the sample space) and count.
> Two coins give HH, HT, TH, TT, so $P(\text{exactly one head}) = \frac{2}{4} = \frac{1}{2}$.''',
            r'''If an item is **not put back**, there is one fewer item for the second pick, so the probabilities change.
> 3 red and 2 blue sweets, two picked without replacement: $P(\text{both red}) = \frac{3}{5} \times \frac{2}{4} = \frac{3}{10}$.
## Tree diagrams
- Multiply **along** the branches for one path.
- **Add** the results of the paths you want.
- The branches from any one point add up to 1.
> $P(\text{one of each}) = \frac{3}{5} \times \frac{2}{4} + \frac{2}{5} \times \frac{3}{4} = \frac{6}{20} + \frac{6}{20} = \frac{3}{5}$''',
        ],
    },
    'Surds': {
        'intro': r'''A surd is a root that can't be written as an exact fraction, like $\sqrt{2}$ or $\sqrt{5}$.
Instead of using rounded decimals, we keep surds exact and simplify them with a few rules.''',
        'levels': [
            r'''! $\sqrt{ab} = \sqrt{a} \times \sqrt{b}$ and $\sqrt{\dfrac{a}{b}} = \dfrac{\sqrt{a}}{\sqrt{b}}$
Find the **largest square factor** (4, 9, 16, 25, 36, ...) and take its root outside.
> $\sqrt{12} = \sqrt{4 \times 3} = 2\sqrt{3}$
> $\sqrt{50} = \sqrt{25 \times 2} = 5\sqrt{2}$
> $\sqrt{72} = \sqrt{36 \times 2} = 6\sqrt{2}$
## Watch out
- $\sqrt{a + b}$ is **not** $\sqrt{a} + \sqrt{b}$.''',
            r'''- Add or subtract **like surds** only, the way you collect like terms: $3\sqrt{2} + 5\sqrt{2} = 8\sqrt{2}$.
- Simplify first: $\sqrt{8} + \sqrt{2} = 2\sqrt{2} + \sqrt{2} = 3\sqrt{2}$.
- Multiply numbers with numbers and surds with surds: $2\sqrt{3} \times 4\sqrt{5} = 8\sqrt{15}$.
! $\sqrt{a} \times \sqrt{a} = a$
> $(2 + \sqrt{3})(1 + \sqrt{3}) = 2 + 2\sqrt{3} + \sqrt{3} + 3 = 5 + 3\sqrt{3}$''',
            r'''To remove a surd from the bottom of a fraction, multiply the top and bottom by a suitable surd.
> $\frac{6}{\sqrt{3}} = \frac{6\sqrt{3}}{\sqrt{3} \times \sqrt{3}} = \frac{6\sqrt{3}}{3} = 2\sqrt{3}$
If the bottom looks like $a + \sqrt{b}$, multiply by its **conjugate** $a - \sqrt{b}$:
! $(a + \sqrt{b})(a - \sqrt{b}) = a^2 - b$
> $\frac{1}{3 + \sqrt{2}} = \frac{3 - \sqrt{2}}{(3 + \sqrt{2})(3 - \sqrt{2})} = \frac{3 - \sqrt{2}}{9 - 2} = \frac{3 - \sqrt{2}}{7}$''',
        ],
    },
    # ------------------------------------------------------------------ CBC
    'Fractions': {
        'intro': r'''A fraction is part of a whole. The bottom number, the **denominator**, says how many equal parts the whole is cut into. The top number, the **numerator**, says how many of those parts you have.''',
        'levels': [
            r'''Multiply or divide the top and bottom by the **same** number to get an equivalent fraction.
> $\frac{2}{3} = \frac{4}{6} = \frac{8}{12}$
> Simplify $\frac{18}{24}$: divide both by 6 to get $\frac{3}{4}$.
## Mixed numbers and improper fractions
> $2\frac{3}{5} = \frac{2 \times 5 + 3}{5} = \frac{13}{5}$
> $\frac{17}{4} = 4\frac{1}{4}$, because four 4s make 16 with 1 left over.''',
            r'''- Make the denominators the same, using the lowest common multiple (LCM).
- Add or subtract the numerators only. Keep the denominator.
- Simplify the answer.
> $\frac{1}{4} + \frac{2}{3} = \frac{3}{12} + \frac{8}{12} = \frac{11}{12}$
> $2\frac{1}{2} - 1\frac{2}{3} = \frac{5}{2} - \frac{5}{3} = \frac{15}{6} - \frac{10}{6} = \frac{5}{6}$
## Watch out
- Never add the denominators: $\frac{1}{2} + \frac{1}{3}$ is not $\frac{2}{5}$.''',
            r'''! Multiply: top times top, bottom times bottom. $\dfrac{a}{b} \times \dfrac{c}{d} = \dfrac{ac}{bd}$
! Divide: flip the second fraction and multiply. $\dfrac{a}{b} \div \dfrac{c}{d} = \dfrac{a}{b} \times \dfrac{d}{c}$
> $\frac{2}{3} \times \frac{9}{10} = \frac{18}{30} = \frac{3}{5}$
> $\frac{3}{4} \div \frac{1}{2} = \frac{3}{4} \times \frac{2}{1} = \frac{6}{4} = 1\frac{1}{2}$
- Change mixed numbers to improper fractions first.
- Cancel common factors before multiplying to keep the numbers small.''',
        ],
    },
    'Rates, Ratio, Proportions and Percentages': {
        'intro': r'''These ideas compare quantities, and you meet them every day: sharing money, discounts in shops, speed on a journey and prices per kilogram.''',
        'levels': [
            r'''A ratio compares quantities in the same units. Simplify it like a fraction.
> $12 : 18 = 2 : 3$ (divide both by 6)
## Sharing in a ratio
- Add the parts to get the total number of parts.
- Divide the amount by the total to find one part.
- Multiply one part by each share.
> Share Sh 600 in the ratio $2 : 3$: there are 5 parts, so one part is Sh 120. The shares are Sh 240 and Sh 360.''',
            r'''"Per cent" means "out of 100".
> 15% of Sh 800 is $\frac{15}{100} \times 800 =$ Sh 120.
! Percentage change $= \dfrac{\text{change}}{\text{original}} \times 100\%$
> A price rises from Sh 250 to Sh 300. The change is Sh 50, so the increase is $\frac{50}{250} \times 100\% = 20\%$.
## Finding the original value
> After a 20% increase a price is Sh 360. So 120% is Sh 360, and 100% is $\frac{360}{120} \times 100 =$ Sh 300.
- Always divide by the **original** value, not the new one.''',
            r'''A **rate** compares two different quantities, like kilometres per hour or shillings per kilogram.
! Speed $= \dfrac{\text{distance}}{\text{time}}$
> 150 km in 2.5 hours: speed $= \frac{150}{2.5} = 60$ km/h.
**Direct proportion:** both go up together. Find the value of one unit first.
> 4 exercise books cost Sh 200, so 1 costs Sh 50 and 7 cost Sh 350.
**Inverse proportion:** one goes up as the other goes down.
> 6 workers take 10 days to build a wall. 1 worker would take 60 days, so 4 workers take $\frac{60}{4} = 15$ days.''',
        ],
    },

    # ------------------------------------------------------------------ Form 3 (more)
    'Quadratic Expressions and Equations II': {
        'intro': r'''In Form 2 you solved quadratic equations by factorising. Many quadratics don't factorise neatly, so this topic gives you two methods that always work: **completing the square** and the **quadratic formula**.
You will finish by turning word problems into quadratic equations.''',
        'levels': [
            r'''A perfect square looks like $(x + a)^2 = x^2 + 2ax + a^2$. The number at the end is **half the coefficient of $x$, squared**.
! $x^2 + bx = \left(x + \dfrac{b}{2}\right)^2 - \left(\dfrac{b}{2}\right)^2$
> $x^2 + 6x + 2 = (x + 3)^2 - 9 + 2 = (x + 3)^2 - 7$
## Solving by completing the square
- Move the number to the other side.
- Add $\left(\frac{b}{2}\right)^2$ to **both** sides.
- Take the square root of both sides. Remember the $\pm$.
> $x^2 + 4x - 5 = 0$: $x^2 + 4x = 5$, so $x^2 + 4x + 4 = 9$
> $(x + 2)^2 = 9$, so $x + 2 = \pm 3$ and $x = 1$ or $x = -5$.
- If the $x^2$ term has a number in front, divide everything by it first.''',
            r'''Completing the square on $ax^2 + bx + c = 0$ gives a formula you can always use:
! $x = \dfrac{-b \pm \sqrt{b^2 - 4ac}}{2a}$
> $2x^2 - 7x + 3 = 0$: $a = 2$, $b = -7$, $c = 3$
> $x = \frac{7 \pm \sqrt{49 - 24}}{4} = \frac{7 \pm 5}{4}$, so $x = 3$ or $x = \frac{1}{2}$.
## The discriminant
The part under the root, $b^2 - 4ac$, tells you how many real roots there are:
- Positive: two different roots.
- Zero: two equal roots (one repeated answer).
- Negative: no real roots.
## Watch out
- Keep the signs of $a$, $b$ and $c$. If $b = -7$, then $-b = 7$ and $b^2 = 49$.
- Divide the **whole** top by $2a$, not just the square root.''',
            r'''- Choose a letter for the unknown and write down what it stands for.
- Write the other quantities in terms of it.
- Form the equation, rearrange it to $= 0$, and solve.
- **Check** each answer makes sense: lengths, ages and numbers of people can't be negative.
> A rectangle's length is 2 m more than its width and its area is 48 m².
> $w(w + 2) = 48$, so $w^2 + 2w - 48 = 0$ and $(w + 8)(w - 6) = 0$.
> $w = -8$ is impossible, so the width is 6 m and the length 8 m.
## Useful facts
- Consecutive numbers: $n$ and $n + 1$. Consecutive even or odd numbers: $n$ and $n + 2$.
- Pythagoras gives quadratics: $a^2 + b^2 = c^2$.''',
        ],
    },
    'Sequences and Series': {
        'intro': r'''A **sequence** is a list of numbers that follows a rule, such as $2, 5, 8, 11$. Each number is a **term**. A **series** is the sum of the terms: $2 + 5 + 8 + 11$.
The two most important kinds are **arithmetic** (add the same number each time) and **geometric** (multiply by the same number each time).''',
        'levels': [
            r'''Look at how you get from one term to the next.
- Adding or subtracting the same number: $4, 7, 10, 13$ (add 3)
- Multiplying by the same number: $3, 6, 12, 24$ (multiply by 2)
- Squares and other patterns: $1, 4, 9, 16$
The **nth term** is a rule that gives any term from its position $n$.
> If $T_n = 3n + 2$: $T_1 = 5$, $T_2 = 8$, $T_{10} = 32$.
## Finding a linear rule
- The difference between terms goes in front of $n$.
- Then adjust with a number so the first term is right.
> $5, 9, 13, 17$: difference 4, so $4n$. When $n = 1$, $4n = 4$, and we need 5, so $T_n = 4n + 1$.''',
            r'''In an arithmetic progression (AP) you add the **common difference** $d$ each time. The first term is $a$.
! $T_n = a + (n - 1)d$
! $S_n = \dfrac{n}{2}\left[2a + (n - 1)d\right]$ or $S_n = \dfrac{n}{2}(a + l)$, where $l$ is the last term
> $3, 7, 11, \ldots$: $a = 3$, $d = 4$, so $T_{15} = 3 + 14 \times 4 = 59$.
> $S_{15} = \frac{15}{2}(3 + 59) = 465$
- Find $d$ by subtracting: $d = T_2 - T_1$. It can be negative.
- To find how many terms there are, solve $a + (n - 1)d = l$ for $n$.''',
            r'''In a geometric progression (GP) you multiply by the **common ratio** $r$ each time.
! $T_n = ar^{n - 1}$
! $S_n = \dfrac{a(r^n - 1)}{r - 1}$ (use $S_n = \dfrac{a(1 - r^n)}{1 - r}$ when $r < 1$)
> $2, 6, 18, \ldots$: $a = 2$, $r = 3$, so $T_5 = 2 \times 3^4 = 162$.
> $S_5 = \frac{2(3^5 - 1)}{3 - 1} = 242$
## Where GPs appear
- Compound interest and growth: multiply by $1 + \frac{\text{rate}}{100}$ each year.
- Depreciation: a machine losing 10% a year keeps $0.9$ of its value each year.
- Find $r$ by dividing: $r = \frac{T_2}{T_1}$.''',
        ],
    },
    'Matrices': {
        'intro': r'''A **matrix** is a rectangular table of numbers in brackets. Matrices store information neatly, such as sales in different shops, and they let you solve simultaneous equations in a new way.
The **order** of a matrix is its number of rows $\times$ number of columns.''',
        'levels': [
            r'''$\begin{pmatrix} 1 & 4 & 2 \\ 3 & 0 & 5 \end{pmatrix}$ has 2 rows and 3 columns, so its order is $2 \times 3$.
## Adding and subtracting
Only matrices of the **same order** can be added or subtracted. Work entry by entry.
> $\begin{pmatrix} 2 & 1 \\ 0 & 3 \end{pmatrix} + \begin{pmatrix} 4 & 5 \\ 1 & 2 \end{pmatrix} = \begin{pmatrix} 6 & 6 \\ 1 & 5 \end{pmatrix}$
## Multiplying by a number
Multiply **every** entry.
> $2\begin{pmatrix} 3 & -1 \\ 0 & 4 \end{pmatrix} = \begin{pmatrix} 6 & -2 \\ 0 & 8 \end{pmatrix}$
- Two matrices are equal only if every matching entry is equal. Use this to find unknowns.''',
            r'''Multiply each **row** of the first matrix by each **column** of the second, and add.
> $\begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix}\begin{pmatrix} 5 \\ 6 \end{pmatrix} = \begin{pmatrix} 1 \times 5 + 2 \times 6 \\ 3 \times 5 + 4 \times 6 \end{pmatrix} = \begin{pmatrix} 17 \\ 39 \end{pmatrix}$
## When can you multiply?
! An $m \times n$ matrix times an $n \times p$ matrix gives an $m \times p$ matrix.
The inside numbers must match. A $2 \times 3$ times a $3 \times 1$ works and gives $2 \times 1$.
## The identity matrix
! $I = \begin{pmatrix} 1 & 0 \\ 0 & 1 \end{pmatrix}$ and $AI = IA = A$
## Watch out
- Order matters: $AB$ is usually not equal to $BA$.
- $A^2$ means $A \times A$, not squaring each entry.''',
            r'''For $A = \begin{pmatrix} a & b \\ c & d \end{pmatrix}$:
! Determinant: $|A| = ad - bc$
! Inverse: $A^{-1} = \dfrac{1}{ad - bc}\begin{pmatrix} d & -b \\ -c & a \end{pmatrix}$
To find the inverse: swap $a$ and $d$, change the signs of $b$ and $c$, then divide by the determinant.
> $A = \begin{pmatrix} 3 & 1 \\ 5 & 2 \end{pmatrix}$: $|A| = 6 - 5 = 1$, so $A^{-1} = \begin{pmatrix} 2 & -1 \\ -5 & 3 \end{pmatrix}$.
- If the determinant is 0, the matrix is **singular** and has no inverse.
## Solving simultaneous equations
> $3x + y = 7$ and $5x + 2y = 12$ become $\begin{pmatrix} 3 & 1 \\ 5 & 2 \end{pmatrix}\begin{pmatrix} x \\ y \end{pmatrix} = \begin{pmatrix} 7 \\ 12 \end{pmatrix}$.
> Multiply both sides by $A^{-1}$: $x = 2(7) - 1(12) = 2$ and $y = -5(7) + 3(12) = 1$.''',
        ],
    },
    # ------------------------------------------------------------------ History, Form 1
    'Introduction to History and Government': {
        'intro': r'''**History** is the study of past events in the lives of human beings. **Government** is the system of people and institutions that rule a country or community.
In this topic you will learn why we study them, and how historians find out about the past when there are no written records.''',
        'levels': [
            r'''## Key words
- **History:** the study of past events in human life.
- **Government:** the people and institutions that make laws, keep order and provide services.
- **Pre-history:** the long period before people could write.
## Why study History and Government?
- To understand how the present grew out of the past.
- To learn our rights and duties as citizens.
- To appreciate our own culture and that of other communities, which builds national unity.
- To learn lessons from past mistakes and successes.
- To prepare for careers such as law, teaching, journalism, diplomacy and administration.
! Today's government grew out of past systems of rule, such as councils of elders and kingdoms. That is why the two subjects are studied together.''',
            r'''Historians collect information from many sources, then compare them.
## Unwritten sources
- **Oral traditions:** stories, songs, proverbs and legends passed on by word of mouth.
- **Archaeology and palaeontology:** remains such as tools, bones, pottery and fossils.
- **Linguistics:** the study of languages. Related languages suggest a shared origin.
- **Anthropology:** the study of people's cultures and ways of life.
## Written and electronic sources
- Books, diaries, letters, newspapers, inscriptions and government records.
- Films, photographs, radio and TV recordings, and the internet.
## Strengths and weaknesses
- Oral traditions are cheap and record the views of ordinary people, but details can be **forgotten or exaggerated** and dates are often missing.
- Written records give dates and detail, but the writer may be **biased**, and they only cover the recent past in much of Africa.''',
            r'''**Archaeology** is the study of the material remains people left behind. **Fossils** are the remains or traces of plants and animals preserved in rock.
## Finding sites
- By chance, for example while digging, farming or building roads.
- By surveying likely areas, such as old lake shores and caves.
- From oral traditions that mention old settlements.
## Dating methods
- **Stratigraphy:** lower layers of rock or soil are usually older than the layers above them.
- **Carbon-14 dating:** for remains of things that were once alive, such as bones, wood and charcoal.
- **Potassium-argon dating:** for volcanic rock at very old sites, such as in the Rift Valley.
- **Dendrochronology:** counting the growth rings of trees.
## Weaknesses of archaeology
- It is expensive and slow, and needs trained experts and equipment.
- Remains can be damaged, and they don't tell us people's names or ideas.''',
        ],
    },
    'Origin and Early Development of Human Beings': {
        'intro': r'''Where did human beings come from? People have different answers, from religious beliefs to scientific theories.
East Africa is central to this story: many of the oldest human fossils and stone tools in the world have been found in Kenya, Tanzania and Ethiopia.''',
        'levels': [
            r'''## Theories of origin
- **Creation theory:** God, a supreme being, created human beings. This is held by many religions.
- **Mythical theory:** each community has its own story of how its first people came to be, such as the Gikuyu story of Gikuyu and Mumbi.
- **Evolution theory:** human beings developed slowly over millions of years from earlier ape-like forms. It was explained by **Charles Darwin** in "On the Origin of Species" (1859).
## Stages of human evolution
- **Australopithecus:** walked upright on two legs.
- **Homo habilis**, "handy man": made simple pebble tools.
- **Homo erectus**, "upright man": walked fully upright, made hand axes and used fire.
- **Homo sapiens**, "wise man": modern human beings.
! Order to remember: Australopithecus, Homo habilis, Homo erectus, Homo sapiens.''',
            r'''The Stone Age was the long period when people made most of their tools from stone. It is divided into three parts.
## Old Stone Age
- Simple **pebble tools** (the Oldowan culture), later shaped **hand axes** (the Acheulian culture).
- People were hunters and gatherers and moved from place to place.
## Middle Stone Age
- Better, lighter tools such as spear points and scrapers.
- Wider use of fire for cooking, warmth and protection.
## Late Stone Age
- **Microliths:** tiny, sharp stone blades fixed to handles to make arrows and spears.
- Rock painting, ornaments, and the first steps towards farming.
## How they lived
- In caves and rock shelters, close to water.
- In small groups, sharing food from hunting and gathering.''',
            r'''Kenya and East Africa have some of the most important prehistoric sites in the world.
- **Olorgesailie** (Kajiado): a huge number of stone hand axes.
- **Koobi Fora** (east of Lake Turkana): many early human fossils and tools.
- **Nariokotome**, near Lake Turkana: the "Turkana Boy", a nearly complete Homo erectus skeleton.
- **Rusinga Island** (Lake Victoria): the Proconsul skull found by Mary Leakey in 1948.
- **Kariandusi** (near Gilgil): hand axes and other stone tools.
- **Hyrax Hill** (Nakuru): pottery and the remains of settlements.
- **Olduvai Gorge** (Tanzania): many tools and fossils found by Louis and Mary Leakey.
## Why so many sites in the Rift Valley?
- Lakes, rivers and game attracted early people.
- Volcanic ash and lake mud covered and preserved their remains, and volcanic rock can be dated.''',
        ],
    },
    'Development of Agriculture': {
        'intro': r'''**Agriculture** means growing crops and keeping animals. Its beginning, about 10 000 years ago, was one of the biggest changes in human history.
Farming let people settle in one place, and settled life led to villages, trade, towns and government.''',
        'levels': [
            r'''**Domestication** means taming plants and animals so that people can grow and keep them. The dog is thought to be one of the first animals domesticated.
## Why did people start farming?
- The climate became drier, so wild plants and animals became scarce.
- The population grew and needed more food.
- People wanted a steady, reliable food supply.
- Through gathering, people had learnt how seeds grow.
## Theories of origin
- **Diffusion theory:** farming began in one place, the Fertile Crescent, and spread to other areas.
- **Independent invention theory:** farming began separately in different places, such as Ethiopia and West Africa.''',
            r'''## Mesopotamia
- Between the **Tigris and Euphrates** rivers, in present-day Iraq. It is part of the **Fertile Crescent**.
- Farmers dug canals to bring river water to their fields and used the **ox-drawn plough**.
- They grew wheat and barley and kept sheep, goats and cattle.
## Egypt
- Farming depended on the **River Nile**, because Egypt has very little rain.
- Every year the Nile flooded and left fertile **silt** on the land.
- **Basin irrigation:** flood water was trapped in fields surrounded by earth banks.
- The **shaduf**, a bucket on a weighted pole, lifted water into channels.
- Crops included wheat, barley and flax (for linen cloth).''',
            r'''## Early crops of Africa
- **Ethiopia:** teff, coffee and ensete (false banana).
- **West Africa:** yams, African rice, sorghum and millet.
- Maize and cassava came much later, from the Americas.
## How farming changed people's lives
- People settled in permanent villages.
- Population grew because food was more reliable.
- Surplus food led to **trade**.
- **Specialisation:** some people became potters, smiths, weavers and traders.
- Leaders and laws developed to share land and settle disputes, the start of **government**.
## Negative effects
- Clearing forests and overgrazing led to soil erosion.
- Disputes and wars over land and cattle became more common.''',
        ],
    },
}
