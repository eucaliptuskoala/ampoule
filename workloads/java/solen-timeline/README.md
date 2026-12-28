# Solen timeline fixture

Adapted from [Solen's CheckInTimelineBuilder at 161e2c1](https://github.com/eucaliptuskoala/solen/blob/161e2c195c5e9ef6d094d2a6e023d6b7f7349119/backend/src/main/java/org/solen/business/checkin/CheckInTimelineBuilder.java).
The original corrects a stored streak for display. It preserves the stored value unless the gap since the previous check-in for that practice exceeds its threshold.

The fixture uses immutable Java 17 records and fixed dates in place of Spring components, database entities and user data. There are no external Gradle plugins or repositories. This isolates compilation, packaging and execution from dependency resolution.

## Expected behaviour

The input in [Main.java](src/main/java/org/solen/Main.java) deliberately interleaves practices and dates.

- Reading (ID 1, two-day threshold) starts with 7 on December 1. December 3 keeps 8 because equality is allowed. December 6 resets 9 to 1 after a three-day gap.
- Running (ID 2, one-day threshold) keeps 5 and 6 on December 4 and 5. These entries must not hide the gap in reading.
- The output has five lines in descending date order. No missing dates are filled.

[expected.csv](expected.csv) is a hand-specified oracle with columns date, practice ID and streak. Only the harness sees this file. Both JAR invocations must match it exactly.

## Run from the Ampoule root

```sh
docker build --network=none -t ampoule-solen:8.14.3-jdk17 - < images/solen.Dockerfile
AMPOULE_SOLEN=1 uv run pytest -W error::ResourceWarning -v tests/test_solen.py
uv run python -m benchmarks.cli run --workload solen-java --scenario build --iterations 20 --output results/solen-java
```

Docker may need to download the base images during image preparation. The integration test disables container networking. Normal benchmark trials retain the default Docker network configuration and use Gradle offline mode.
