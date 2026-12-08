// Clock plugin: starts a countdown timer from a key.
import streamDeck, { action, SingletonAction } from "@elgato/streamdeck";

@action({ UUID: "com.example.other.start" })
class StartTimerAction extends SingletonAction {
  onKeyDown(ev) {
    return ev.action.setTitle("05:00");
  }
}

streamDeck.actions.registerAction(new StartTimerAction());
streamDeck.connect();
