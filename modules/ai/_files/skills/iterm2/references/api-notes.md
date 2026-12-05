# iTerm2 API notes: what works and what does not

Everything on this page was measured on 2026-12-05 with iTerm2 3.7.4 and the Python package
`iterm2` 2.20 (nixpkgs). The API changes between iTerm2 releases; measure again before you rely
on a line after a major update.

## Connection

- The API server was on (`defaults read com.googlecode.iterm2 EnableAPIServer` gave `1`).
- A script started from a Claude Code session connected without a dialog and without leaving the
  sandbox. If iTerm2 is not running, or the setting is off, the connection fails and `+iterm2`
  exits 69.

## Browser panes

- A browser pane is an ordinary `Session`. Its profile has the key `Custom Command` set to
  `Browser`. `Profile.custom_command` is `None` for every profile, so the key must be read from
  `all_properties`.
- **The API does not give the URL of a browser pane.** Session variables carry the host name
  (`hostname`), the title (`autoName`) and `jobPid` 0, nothing else. The AppleScript dictionary
  has no URL or browser entry either.
- `Session.async_load_url(url)` loads a page. It raises an `RPCException` when the session is no
  browser pane, the URL is invalid or the user denies the domain. The first load from a domain
  makes iTerm2 ask the user. In a restore on 2026-12-05 the call ended in `RPCException: Timeout`
  while the question was open. The dialog (screenshot from the user, same day) reads "A script
  wants to load a URL in this browser session. Allow loading URLs from <host>?" with the box
  "Remember my choice" and the buttons Cancel and OK. **Cancel is the default button**, so a
  press on Return denies. After the user had answered, `browse` and a restore with a browser
  pane both ran without a timeout (`4 ok, 0 skip, 0 error`). Whether the answer was remembered
  was not measured.
- iTerm2's browser history (`~/Library/Application Support/iTerm2/browserdb-*.sqlite`, table
  `BrowserHistory`) has `url`, `title`, `visitDate` and `sessionGuid`. `sessionGuid` equals the
  profile GUID (globally unique identifier) of the session (`Session.async_get_profile().guid`), not `session_id`. Of three
  open browser panes, one had rows; the newest row matched its title. This is the only source of
  full URLs that `+iterm2` uses (see `snapshot-format.md`).
- A saved arrangement stores an `Initial URL` per browser pane. It does not follow navigation:
  for one pane it named the search start page while the pane showed a GitHub repository.
  `Arrangement.async_save` also has no delete counterpart in the API: a test arrangement stays in
  the user's settings until the user deletes it.

## Layout

- A tab with one pane arrives as a `Splitter` with one child. `+iterm2` folds it into the pane.
- `Window.async_create` can return before the window knows its tab: `current_tab` was `None`
  during a restore. `+iterm2` fetches the window from the app again until a session shows up.
- Split sizes are not read or written. `Tab.async_update_layout` and `Session.preferred_size`
  exist, but their effect on dividers is not measured.

## Other

- `Session.async_send_text` types text. Return is `\r`; `\n` is a line feed, which not every
  program treats as Return.
- `Session.async_get_variable("commandLine")` can hold secrets, so `tree` leaves it out unless
  asked with `--full`.

Origin: measurements by the author of the skill on 2026-12-05. Limits: one machine, one iTerm2
version, three browser panes; the history result in particular is a small sample.
