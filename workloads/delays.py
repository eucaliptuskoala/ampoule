"""Compare a finite delay with the same delay interrupted by GNU timeout."""

DELAYS = [
    ('delay', 'sleep 0.3'),
    ('guard', 'timeout 0.1 sleep 0.3'),
]
