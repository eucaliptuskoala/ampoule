package org.solen;

import java.time.LocalDate;

public record CheckIn(Practice practice, LocalDate date, int streak) {}
