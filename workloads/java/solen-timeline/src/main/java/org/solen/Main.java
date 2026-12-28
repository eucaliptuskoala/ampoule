package org.solen;

import java.time.LocalDate;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        var reading = new Practice(1, 2);
        var running = new Practice(2, 1);
        var start = LocalDate.of(2026, 12, 1);
        var input = List.of(
            new CheckIn(reading, start.plusDays(5), 9),
            new CheckIn(running, start.plusDays(3), 5),
            new CheckIn(reading, start, 7),
            new CheckIn(running, start.plusDays(4), 6),
            new CheckIn(reading, start.plusDays(2), 8)
        );

        for (CheckIn entry : new CheckInTimelineBuilder().buildTimeline(input)) {
            System.out.println(entry.date() + "," + entry.practice().id() + "," + entry.streak());
        }
    }
}
