package com.example.alerts;

import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.filter.Filter;
import ch.qos.logback.core.spi.FilterReply;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;

@Component("errorAlertFilter")
public class ErrorAlertFilter extends Filter<ILoggingEvent> {

    private static final Pattern ALERT = Pattern.compile("Connection (refused|reset)");

    @Override
    public FilterReply decide(ILoggingEvent event) {
        return ALERT.matcher(event.getFormattedMessage()).find()
                ? FilterReply.ACCEPT
                : FilterReply.NEUTRAL;
    }
}
