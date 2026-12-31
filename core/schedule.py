"""Pure time-table arithmetic: no models, usable in any booking project."""

# Python's date.weekday() numbers, in the order of a Bangladeshi week
WEEKDAYS = [(5, "শনি"), (6, "রবি"), (0, "সোম"), (1, "মঙ্গল"), (2, "বুধ"), (3, "বৃহস্পতি"), (4, "শুক্র")]
EVERY_DAY = frozenset(range(7))


def as_day_set(days):
    """An empty list means every day."""
    return frozenset(int(d) for d in days) if days else EVERY_DAY


def times_overlap(start_a, end_a, start_b, end_b):
    """Touching ends (4:00-5:00 and 5:00-6:00) do not overlap."""
    return start_a < end_b and start_b < end_a


def slots_clash(a, b):
    """Any two objects with ``days``, ``start_time`` and ``end_time``."""
    return bool(as_day_set(a.days) & as_day_set(b.days)) and times_overlap(
        a.start_time, a.end_time, b.start_time, b.end_time
    )


def week_of(slots):
    """[(day number, day name, [slots in time order])] from Saturday to Friday."""
    slots = sorted(slots, key=lambda slot: (slot.start_time is None, slot.start_time))
    return [(number, name, [s for s in slots if number in as_day_set(s.days)]) for number, name in WEEKDAYS]
