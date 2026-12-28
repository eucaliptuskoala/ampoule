package org.solen;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

public class CheckInTimelineBuilder {
    public List<CheckIn> buildTimeline(List<CheckIn> input) {
        var groups = input.stream().collect(Collectors.groupingBy(entry -> entry.practice().id()));
        List<CheckIn> timeline = new ArrayList<>();

        for (var group : groups.values()) {
            group.sort(Comparator.comparing(CheckIn::date));
            int threshold = group.get(0).practice().thresholdDays();
            CheckIn previous = null;
            for (CheckIn current : group) {
                if (previous != null && current.date().toEpochDay() - previous.date().toEpochDay() > threshold) {
                    current = new CheckIn(current.practice(), current.date(), 1);
                }
                timeline.add(current);
                previous = current;
            }
        }

        timeline.sort(Comparator.comparing(CheckIn::date).reversed());
        return timeline;
    }
}
