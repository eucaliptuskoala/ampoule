"""Upload only build inputs. Keep expected.csv on the host as an independent reference."""

from pathlib import Path

PROJECT = Path(__file__).parent / 'java/solen-timeline'
SOURCES = ('settings.gradle', 'build.gradle', *(
    f'src/main/java/org/solen/{name}.java'
    for name in ('CheckIn', 'Practice', 'CheckInTimelineBuilder', 'Main')
))
BUILD = 'gradle --offline --no-daemon --no-build-cache --console=plain clean jar'
RUN = 'java -jar build/libs/solen-timeline.jar'
EXPECTED = (PROJECT / 'expected.csv').read_text()
