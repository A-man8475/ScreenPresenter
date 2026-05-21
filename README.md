# Private Sticky Note

A small Windows desktop sticky-note app that asks Windows to exclude the note window from screen capture.

## Run

```powershell
python .\app.py
```

To run without a console window, double-click `run_hidden.vbs`.

## Install

Run `install.ps1` once to copy the app into your local Windows app folder and create a Desktop shortcut named **Java APS**.

Run `uninstall.ps1` to remove the shortcut and installed copy.

## Private Mode

Private mode is enabled automatically when the app starts. It uses Windows `SetWindowDisplayAffinity` with `WDA_EXCLUDEFROMCAPTURE`.
When Windows and the sharing app support it, the sticky note is omitted from screen captures and screen shares.

The **Transparent** button makes the note see-through on your own screen. Windows does not allow true transparency and capture exclusion together in this app, so private mode is restored when Transparent is turned off.

This is not a perfect privacy guarantee:

- Some apps may ignore the Windows capture-exclusion flag.
- Some apps may show a protected black rectangle instead of fully excluding the window.
- A physical camera pointed at the screen will still see it.
- Older Windows builds may only show a blank protected window instead of fully excluding it.

Before presenting, test it with the exact app you use for sharing, such as Teams, Zoom, Meet, OBS, or Discord.

## Shortcuts

- `Ctrl+S`: save
- `Ctrl+Q`: quit
- `Ctrl+Space`: hide or show the note
- `Ctrl+N`: add a new page
- `Ctrl+Left`: previous page
- `Ctrl+Right`: next page
- `Ctrl+F`: focus search on the current page
- `Enter` in search: jump to the next match
- `Esc` in search: clear search

Use the **List** button in the bottom-left corner to open all pages. Click a page name to switch to it and close the list, use **Edit** to rename it, or **x** to delete it.

Your note is saved at `%APPDATA%\PrivateStickyNote\note.json`.

## Checkpoints

- Stage 1 is saved in the local `stage-1` folder.
- Stage 2 is saved in the local `stage-2` folder.
- Stage 3 is saved in the local `stage-3` folder.

Copy a stage's files back into this folder if you want to return to that version later.
