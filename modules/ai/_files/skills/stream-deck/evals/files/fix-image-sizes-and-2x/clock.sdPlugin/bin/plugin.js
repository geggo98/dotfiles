// Clock plugin: shows the current time on a key.
import streamDeck, { action, SingletonAction } from "@elgato/streamdeck";

@action({ UUID: "com.example.clock.time" })
class TimeAction extends SingletonAction {
  onWillAppear(ev) {
    return ev.action.setTitle(new Date().toLocaleTimeString().slice(0, 5));
  }
}

streamDeck.actions.registerAction(new TimeAction());
streamDeck.connect();
