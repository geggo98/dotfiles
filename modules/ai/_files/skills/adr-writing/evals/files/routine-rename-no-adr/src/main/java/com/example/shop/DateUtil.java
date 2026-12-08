package com.example.shop;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;

/** Small date helpers used by the order views. */
final class DateUtil {
    private static final DateTimeFormatter ISO = DateTimeFormatter.ISO_LOCAL_DATE;

    private DateUtil() {}

    static String format(LocalDate date) {
        return ISO.format(date);
    }

    static LocalDate parse(String text) {
        return LocalDate.parse(text, ISO);
    }
}
