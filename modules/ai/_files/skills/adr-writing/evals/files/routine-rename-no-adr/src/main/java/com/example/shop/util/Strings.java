package com.example.shop.util;

/** String helpers. Helpers live in this package, named as the plural of the type they serve. */
public final class Strings {
    private Strings() {}

    public static boolean isBlank(String s) {
        return s == null || s.isBlank();
    }
}
