"""Bangladesh board grading (SSC/HSC). Pure functions, no models."""
from decimal import ROUND_HALF_UP, Decimal

# (minimum percent, letter, point)
SCALE = [
    (80, "A+", Decimal("5.0")),
    (70, "A", Decimal("4.0")),
    (60, "A-", Decimal("3.5")),
    (50, "B", Decimal("3.0")),
    (40, "C", Decimal("2.0")),
    (33, "D", Decimal("1.0")),
    (0, "F", Decimal("0.0")),
]


def grade(score, out_of):
    """(letter, point) for one paper."""
    if not out_of:
        raise ValueError("out_of must be more than zero")
    percent = Decimal(score) * 100 / Decimal(out_of)
    for minimum, letter, point in SCALE:
        if percent >= minimum:
            return letter, point
    return "F", Decimal("0.0")


def gpa(points):
    """Average point; one failed subject makes the whole result 0."""
    points = [Decimal(p) for p in points]
    if not points or 0 in points:
        return Decimal("0.00")
    return (sum(points) / len(points)).quantize(Decimal("0.01"), ROUND_HALF_UP)


def rank(scores):
    """{key: score} -> {key: position}. Equal scores share a position (1, 2, 2, 4)."""
    ordered = sorted(scores.values(), reverse=True)
    return {key: ordered.index(score) + 1 for key, score in scores.items()}
