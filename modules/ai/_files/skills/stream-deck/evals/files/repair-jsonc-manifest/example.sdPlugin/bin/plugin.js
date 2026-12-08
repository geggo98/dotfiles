// Example plugin: toggles a mute flag and shows it on the key.
import streamDeck, { action, SingletonAction } from "@elgato/streamdeck";

@action({ UUID: "com.example.mute.toggle" })
class ToggleAction extends SingletonAction {
  onKeyDown(ev) {
    return ev.action.setState(ev.payload.state === 0 ? 1 : 0);
  }
}

streamDeck.actions.registerAction(new ToggleAction());
streamDeck.connect();
