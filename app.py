import ctypes
import json
import os
import sys
import tkinter as tk
import time
from pathlib import Path
from tkinter import messagebox


APP_DIR = Path(os.getenv("APPDATA", Path.home())) / "PrivateStickyNote"
STATE_FILE = APP_DIR / "note.json"
DEFAULT_PAGE = {"title": "Page 1", "text": "Type private notes here..."}

WDA_NONE = 0x00000000
WDA_MONITOR = 0x00000001
WDA_EXCLUDEFROMCAPTURE = 0x00000011
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_FRAMECHANGED = 0x0020
GA_ROOT = 2
VK_SPACE = 0x20
VK_CONTROL = 0x11

COLORS = {
    "Yellow": {"bg": "#fff6a8", "fg": "#282414", "bar": "#f5dc5c"},
    "Mint": {"bg": "#c8f7dc", "fg": "#122319", "bar": "#72dca1"},
    "Rose": {"bg": "#ffd6dd", "fg": "#2c1519", "bar": "#f29aaa"},
    "Blue": {"bg": "#d8edff", "fg": "#122032", "bar": "#9bcdf7"},
    "Charcoal": {"bg": "#202124", "fg": "#f4f4f2", "bar": "#34363a"},
}


def is_windows() -> bool:
    return sys.platform.startswith("win")


def remove_layered_window_style(hwnd: int) -> None:
    if not is_windows():
        return

    user32 = ctypes.WinDLL("user32", use_last_error=True)

    if ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_long):
        get_window_long = user32.GetWindowLongW
        set_window_long = user32.SetWindowLongW
    else:
        get_window_long = user32.GetWindowLongPtrW
        set_window_long = user32.SetWindowLongPtrW

    get_window_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
    get_window_long.restype = ctypes.c_longlong
    set_window_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_longlong]
    set_window_long.restype = ctypes.c_longlong

    ex_style = get_window_long(hwnd, GWL_EXSTYLE)
    if ex_style & WS_EX_LAYERED:
        set_window_long(hwnd, GWL_EXSTYLE, ex_style & ~WS_EX_LAYERED)
        user32.SetWindowPos(
            hwnd,
            None,
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED,
        )


def hide_taskbar_icon(hwnd: int) -> None:
    if not is_windows():
        return

    user32 = ctypes.WinDLL("user32", use_last_error=True)

    if ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_long):
        get_window_long = user32.GetWindowLongW
        set_window_long = user32.SetWindowLongW
    else:
        get_window_long = user32.GetWindowLongPtrW
        set_window_long = user32.SetWindowLongPtrW

    get_window_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
    get_window_long.restype = ctypes.c_longlong
    set_window_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_longlong]
    set_window_long.restype = ctypes.c_longlong

    hwnd = get_capture_hwnd(hwnd)
    ex_style = get_window_long(hwnd, GWL_EXSTYLE)
    ex_style = (ex_style & ~WS_EX_APPWINDOW) | WS_EX_TOOLWINDOW
    set_window_long(hwnd, GWL_EXSTYLE, ex_style)
    user32.SetWindowPos(
        hwnd,
        None,
        0,
        0,
        0,
        0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED,
    )


def get_capture_hwnd(hwnd: int) -> int:
    if not is_windows():
        return hwnd

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    user32.GetAncestor.restype = ctypes.c_void_p

    root_hwnd = user32.GetAncestor(hwnd, GA_ROOT)
    return int(root_hwnd or hwnd)


def set_capture_exclusion(hwnd: int, enabled: bool) -> tuple[bool, str]:
    if not is_windows():
        return False, "Screen-capture exclusion is only available on Windows."

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SetWindowDisplayAffinity.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    user32.SetWindowDisplayAffinity.restype = ctypes.c_bool

    hwnd = get_capture_hwnd(hwnd)
    affinity = WDA_EXCLUDEFROMCAPTURE if enabled else WDA_NONE

    if user32.SetWindowDisplayAffinity(hwnd, affinity):
        return True, "Capture shield enabled." if enabled else "Capture shield disabled."

    # Stage 1 behavior: if full exclusion is unavailable, use Windows' monitor-only protection.
    if enabled and user32.SetWindowDisplayAffinity(hwnd, WDA_MONITOR):
        return True, "Fallback shield enabled. Some capture tools may show a blank window."

    error = ctypes.get_last_error()
    details = f" Error code: {error}" if error else ""
    return False, "Windows rejected the capture setting. Try turning off transparency or updating Windows." + details


def is_key_down(virtual_key: int) -> bool:
    if not is_windows():
        return False

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    return bool(user32.GetAsyncKeyState(virtual_key) & 0x8000)


class StickyNoteApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Java APS")
        self.root.geometry("400x560+120+120")
        self.root.minsize(330, 360)
        self.root.attributes("-topmost", True)

        self.always_on_top = tk.BooleanVar(value=True)
        self.transparent_mode = tk.BooleanVar(value=False)
        self.color_name = tk.StringVar(value="Yellow")
        self.opacity = tk.DoubleVar(value=0.96)
        self.status = tk.StringVar(value="Starting...")
        self.page_label = tk.StringVar(value="Page 1/1")
        self.page_title = tk.StringVar(value="Page 1")
        self.search_text = tk.StringVar(value="Search")
        self.pages = [DEFAULT_PAGE.copy()]
        self.current_page_index = 0
        self._save_after_id = None
        self._search_match_starts = []
        self._active_search_match = -1
        self._search_placeholder_active = True
        self._page_list_visible = False
        self._editing_page_index = None
        self._is_hidden = False
        self._toggle_shortcut_was_down = False
        self._last_toggle_time = 0.0

        self._drag_start_x = 0
        self._drag_start_y = 0

        self._build_ui()
        self._load_state()
        self._apply_theme()
        self._apply_opacity()
        self._apply_topmost()

        self.root.after(150, self._hide_from_taskbar)
        self.root.after(250, self._enable_capture_shield)
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self.root.bind("<Control-s>", lambda _event: self._save_state(show_status=True))
        self.root.bind("<Control-q>", lambda _event: self._close())
        self.root.bind("<Control-n>", lambda _event: self._add_page())
        self.root.bind("<Control-Left>", lambda _event: self._previous_page())
        self.root.bind("<Control-Right>", lambda _event: self._next_page())
        self.root.bind("<Control-f>", lambda _event: self._focus_search())
        self.root.after(300, self._watch_toggle_shortcut)

    def _build_ui(self) -> None:
        self.root.configure(bg="#f7f4ef")

        self.titlebar = tk.Frame(self.root, bd=0, highlightthickness=0)
        self.titlebar.pack(fill="x")
        self.titlebar.bind("<ButtonPress-1>", self._start_drag)
        self.titlebar.bind("<B1-Motion>", self._drag)

        self.add_button = tk.Button(
            self.titlebar,
            text="+",
            command=self._add_page,
            relief="flat",
            width=3,
            padx=0,
            pady=2,
            font=("Segoe UI", 14, "bold"),
        )
        self.add_button.pack(side="left", padx=(10, 6), pady=10)

        self.title_entry = tk.Entry(
            self.titlebar,
            textvariable=self.page_title,
            font=("Segoe UI", 10, "bold"),
            bd=0,
            highlightthickness=0,
            relief="flat",
            insertwidth=2,
            width=14,
        )
        self.title_entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=14, ipady=4)
        self.title_entry.bind("<KeyRelease>", self._on_title_changed)
        self.title_entry.bind("<FocusOut>", lambda _event: self._save_state(show_status=False))

        self.search_entry = tk.Entry(
            self.titlebar,
            textvariable=self.search_text,
            font=("Segoe UI", 10),
            bd=0,
            highlightthickness=0,
            relief="flat",
            width=26,
            insertwidth=2,
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=14, ipady=5)
        self.search_entry.bind("<KeyRelease>", self._on_search_changed)
        self.search_entry.bind("<Return>", lambda _event: self._next_search_match())
        self.search_entry.bind("<Escape>", lambda _event: self._clear_search())
        self.search_entry.bind("<FocusIn>", self._on_search_focus_in)
        self.search_entry.bind("<FocusOut>", self._on_search_focus_out)

        controls = tk.Frame(self.root, bd=0, highlightthickness=0)
        controls.pack(side="bottom", fill="x", padx=0, pady=0)

        self.content_frame = tk.Frame(self.root, bd=0, highlightthickness=0)
        self.content_frame.pack(fill="both", expand=True)

        self.text = tk.Text(
            self.content_frame,
            wrap="word",
            undo=True,
            bd=0,
            highlightthickness=0,
            insertwidth=2,
            font=("Segoe UI", 10),
            padx=12,
            pady=10,
        )
        self.text.pack(fill="both", expand=True)
        self.text.tag_configure("search_match", background="#fff2a8")
        self.text.tag_configure("search_active", background="#ffb347")
        self.text.tag_raise("search_active", "search_match")
        self.text.bind("<<Modified>>", self._on_modified)

        self.page_list_button = tk.Button(
            controls,
            text="List",
            command=self._toggle_page_list,
            width=5,
            relief="flat",
            font=("Segoe UI", 12),
        )
        self.page_list_button.pack(side="left", padx=(8, 4), pady=6)

        self.previous_button = tk.Button(
            controls,
            text="<",
            command=self._previous_page,
            width=3,
            relief="flat",
        )
        self.previous_button.pack(side="left", padx=(0, 4))

        self.page_count_label = tk.Label(controls, textvariable=self.page_label, anchor="w", font=("Segoe UI", 8, "bold"))
        self.page_count_label.pack(side="left", padx=(0, 4))

        self.next_button = tk.Button(
            controls,
            text=">",
            command=self._next_page,
            width=3,
            relief="flat",
        )
        self.next_button.pack(side="left", padx=(0, 8))

        self.transparent_button = tk.Checkbutton(
            controls,
            text="T",
            variable=self.transparent_mode,
            command=self._toggle_transparency,
            indicatoron=False,
            padx=8,
            pady=3,
            relief="flat",
        )
        self.transparent_button.pack(side="right", padx=(0, 8), pady=6)

        self.pin_button = tk.Checkbutton(
            controls,
            text="Pin",
            variable=self.always_on_top,
            command=self._apply_topmost,
            indicatoron=False,
            padx=8,
            pady=3,
            relief="flat",
        )
        self.pin_button.pack(side="right", padx=(0, 8), pady=6)

        self.opacity_scale = tk.Scale(
            controls,
            from_=0.45,
            to=1.0,
            resolution=0.01,
            orient="horizontal",
            variable=self.opacity,
            showvalue=False,
            command=lambda _value: self._apply_opacity(),
            length=90,
            bd=0,
            highlightthickness=0,
        )
        self.opacity_scale.pack(side="right", padx=(0, 8), pady=5)
        self.opacity_scale.configure(state="disabled")

        self.status_label = tk.Label(controls, textvariable=self.status, anchor="e", font=("Segoe UI", 8))
        self.status_label.pack(side="right", padx=(8, 10))

        self.page_list_frame = tk.Frame(self.content_frame, bd=0, highlightthickness=0)
        self.page_list_frame.place_forget()

    def _start_drag(self, event: tk.Event) -> None:
        self._drag_start_x = event.x
        self._drag_start_y = event.y

    def _drag(self, event: tk.Event) -> None:
        x = self.root.winfo_x() + event.x - self._drag_start_x
        y = self.root.winfo_y() + event.y - self._drag_start_y
        self.root.geometry(f"+{x}+{y}")

    def _apply_theme(self) -> None:
        bg = "#ffffff"
        chrome = "#f7f4ef"
        ink = "#1d1d1f"
        accent = "#ffd400"

        self.root.configure(bg=chrome)
        self.titlebar.configure(bg=chrome)
        self.content_frame.configure(bg=bg)
        self.text.configure(bg=bg, fg=ink, insertbackground=accent)
        self.title_entry.configure(bg=bg, fg=ink, insertbackground=accent)
        self.search_entry.configure(
            bg=accent,
            fg=ink,
            insertbackground=ink,
            highlightbackground=accent,
            highlightcolor=accent,
        )

        for widget in (
            self.page_list_button,
            self.pin_button,
            self.add_button,
            self.previous_button,
            self.next_button,
            self.page_count_label,
            self.transparent_button,
            self.status_label,
        ):
            widget.configure(bg=chrome, fg=ink, activebackground="#ece7df", activeforeground=ink)

        self.opacity_scale.configure(bg=chrome, troughcolor=bg, activebackground=accent)
        self.page_list_frame.configure(bg=chrome)
        self.status.set("Saved")

    def _apply_opacity(self) -> None:
        if self.transparent_mode.get():
            self.root.attributes("-alpha", self.opacity.get())
            return

        # Stage 1 behavior: do not touch alpha while private mode is active.
        # Even alpha=1.0 can leave Tk as a layered window on Windows.

    def _toggle_transparency(self) -> None:
        if self.transparent_mode.get():
            set_capture_exclusion(self.root.winfo_id(), False)
            self.opacity_scale.configure(state="normal")
            if self.opacity.get() > 0.85:
                self.opacity.set(0.62)
            self._apply_opacity()
            self.status.set("Transparent")
            return

        self.opacity_scale.configure(state="disabled")
        self.root.attributes("-alpha", 1.0)
        self.root.update_idletasks()
        remove_layered_window_style(get_capture_hwnd(self.root.winfo_id()))
        self.root.after(100, self._enable_capture_shield)

    def _hide_from_taskbar(self) -> None:
        self.root.update_idletasks()
        hide_taskbar_icon(self.root.winfo_id())

    def _hide_window(self) -> None:
        self._save_state(show_status=False)
        self.root.withdraw()
        self._is_hidden = True

    def _watch_toggle_shortcut(self) -> None:
        shortcut_is_down = is_key_down(VK_CONTROL) and is_key_down(VK_SPACE)
        now = time.monotonic()
        if shortcut_is_down and not self._toggle_shortcut_was_down and now - self._last_toggle_time > 0.35:
            self._last_toggle_time = now
            self._toggle_window_visibility()

        self._toggle_shortcut_was_down = shortcut_is_down
        self.root.after(80, self._watch_toggle_shortcut)

    def _toggle_window_visibility(self) -> None:
        if self._is_hidden:
            self.root.deiconify()
            self.root.lift()
            self._apply_topmost()
            self._is_hidden = False
            self.root.after(100, self._enable_capture_shield)
            self.status.set("Visible")
            return

        self._hide_window()

    def _apply_topmost(self) -> None:
        self.root.attributes("-topmost", self.always_on_top.get())
        self.status.set("Pinned" if self.always_on_top.get() else "Unpinned")
        self._save_state(show_status=False)

    def _current_page(self) -> dict[str, str]:
        return self.pages[self.current_page_index]

    def _save_current_page_text(self) -> None:
        self._current_page()["text"] = self.text.get("1.0", "end-1c")
        title = self.page_title.get().strip()
        self._current_page()["title"] = title or f"Page {self.current_page_index + 1}"

    def _load_current_page_text(self) -> None:
        page = self._current_page()
        self.text.delete("1.0", "end")
        self.text.insert("1.0", page.get("text", ""))
        self.text.edit_modified(False)
        self._update_page_ui()
        self._search_current_page()

    def _update_page_ui(self) -> None:
        total = len(self.pages)
        number = self.current_page_index + 1
        self.page_label.set(f"Page {number}/{total}")
        self.page_title.set(self._current_page().get("title") or f"Page {number}")
        self.previous_button.configure(state=("normal" if self.current_page_index > 0 else "disabled"))
        self.next_button.configure(state=("normal" if self.current_page_index < total - 1 else "disabled"))
        if self._page_list_visible:
            self._refresh_page_list()

    def _on_title_changed(self, _event: tk.Event) -> None:
        title = self.page_title.get().strip()
        self._current_page()["title"] = title or f"Page {self.current_page_index + 1}"
        self.status.set("Editing")
        if self._page_list_visible:
            self._refresh_page_list()
        if self._save_after_id:
            self.root.after_cancel(self._save_after_id)
        self._save_after_id = self.root.after(450, lambda: self._save_state(show_status=False))

    def _toggle_page_list(self) -> None:
        if self._page_list_visible:
            self._hide_page_list()
            return

        self._show_page_list()

    def _show_page_list(self) -> None:
        self._save_current_page_text()
        self._page_list_visible = True
        self._editing_page_index = None
        self._refresh_page_list()
        self.page_list_frame.place(x=0, y=0, relheight=1.0, width=260)
        self.page_list_frame.lift()

    def _hide_page_list(self) -> None:
        self._page_list_visible = False
        self._editing_page_index = None
        self.page_list_frame.place_forget()

    def _refresh_page_list(self) -> None:
        for child in self.page_list_frame.winfo_children():
            child.destroy()

        header = tk.Label(
            self.page_list_frame,
            text="Pages",
            anchor="w",
            font=("Segoe UI", 10, "bold"),
            bg="#f7f4ef",
            fg="#1d1d1f",
            padx=12,
            pady=10,
        )
        header.pack(fill="x")

        for index, page in enumerate(self.pages):
            self._build_page_list_row(index, page.get("title") or f"Page {index + 1}")

        new_button = tk.Button(
            self.page_list_frame,
            text="+ New note",
            command=self._add_page_from_list,
            relief="flat",
            anchor="w",
            bg="#f7f4ef",
            fg="#1d1d1f",
            activebackground="#ece7df",
            activeforeground="#1d1d1f",
            padx=12,
            pady=8,
            font=("Segoe UI", 10, "bold"),
        )
        new_button.pack(fill="x", padx=8, pady=(10, 0))

    def _build_page_list_row(self, index: int, title: str) -> None:
        row_bg = "#ffffff" if index == self.current_page_index else "#f7f4ef"
        row = tk.Frame(self.page_list_frame, bd=0, highlightthickness=0, bg=row_bg)
        row.pack(fill="x", padx=8, pady=2)

        if self._editing_page_index == index:
            title_var = tk.StringVar(value=title)
            title_entry = tk.Entry(
                row,
                textvariable=title_var,
                bd=0,
                relief="flat",
                bg=row_bg,
                fg="#1d1d1f",
                insertbackground="#ffd400",
                font=("Segoe UI", 10),
            )
            title_entry.pack(side="left", fill="x", expand=True, padx=(8, 4), pady=8)
            title_entry.focus_set()
            title_entry.select_range(0, "end")
            title_entry.bind("<Return>", lambda _event, i=index, v=title_var: self._finish_page_rename(i, v.get()))
            title_entry.bind("<FocusOut>", lambda _event, i=index, v=title_var: self._finish_page_rename(i, v.get()))
        else:
            title_button = tk.Button(
                row,
                text=self._short_page_title(title),
                command=lambda i=index: self._select_page_from_list(i),
                relief="flat",
                anchor="w",
                bg=row_bg,
                fg="#1d1d1f",
                activebackground="#ece7df",
                activeforeground="#1d1d1f",
                padx=8,
                pady=8,
                font=("Segoe UI", 10),
            )
            title_button.pack(side="left", fill="x", expand=True)

        delete_button = tk.Button(
            row,
            text="x",
            command=lambda i=index: self._delete_page(i),
            relief="flat",
            bg=row_bg,
            fg="#1d1d1f",
            activebackground="#ece7df",
            activeforeground="#1d1d1f",
            padx=7,
            pady=6,
            font=("Segoe UI", 10),
        )
        delete_button.pack(side="right")

        edit_button = tk.Button(
            row,
            text="Edit",
            command=lambda i=index: self._start_page_rename(i),
            relief="flat",
            bg=row_bg,
            fg="#1d1d1f",
            activebackground="#ece7df",
            activeforeground="#1d1d1f",
            padx=6,
            pady=6,
            font=("Segoe UI", 8),
        )
        edit_button.pack(side="right", padx=(2, 0))

    def _short_page_title(self, title: str) -> str:
        if len(title) <= 24:
            return title
        return title[:21] + "..."

    def _select_page_from_list(self, index: int) -> None:
        if not 0 <= index < len(self.pages):
            return

        self._save_current_page_text()
        self.current_page_index = index
        self._load_current_page_text()
        self._save_state(show_status=False)
        self._hide_page_list()

    def _start_page_rename(self, index: int) -> None:
        self._editing_page_index = index
        self._refresh_page_list()

    def _finish_page_rename(self, index: int, title: str) -> None:
        if not 0 <= index < len(self.pages):
            return

        clean_title = title.strip() or f"Page {index + 1}"
        self.pages[index]["title"] = clean_title
        if index == self.current_page_index:
            self.page_title.set(clean_title)
        self._editing_page_index = None
        self._save_state(show_status=False)
        if self._page_list_visible:
            self._refresh_page_list()

    def _delete_page(self, index: int) -> None:
        if len(self.pages) == 1:
            messagebox.showinfo("Pages", "At least one page is required.")
            return

        if not 0 <= index < len(self.pages):
            return

        title = self.pages[index].get("title") or f"Page {index + 1}"
        if not messagebox.askyesno("Delete page", f"Delete '{title}'?"):
            return

        del self.pages[index]
        if self.current_page_index >= len(self.pages):
            self.current_page_index = len(self.pages) - 1
        elif index < self.current_page_index:
            self.current_page_index -= 1

        self._load_current_page_text()
        self._save_state(show_status=True)
        if self._page_list_visible:
            self._refresh_page_list()

    def _add_page_from_list(self) -> None:
        self._add_page()
        self._show_page_list()

    def _focus_search(self) -> None:
        self._on_search_focus_in(None)
        self.search_entry.focus_set()
        self.search_entry.select_range(0, "end")

    def _clear_search(self) -> None:
        self.search_text.set("")
        self._search_placeholder_active = False
        self._search_current_page()
        self.text.focus_set()

    def _on_search_focus_in(self, _event=None) -> None:
        if self._search_placeholder_active:
            self.search_text.set("")
            self._search_placeholder_active = False

    def _on_search_focus_out(self, _event: tk.Event) -> None:
        if not self.search_text.get():
            self._search_placeholder_active = True
            self.search_text.set("Search")

    def _on_search_changed(self, event: tk.Event) -> None:
        if event.keysym in {"Return", "Escape"}:
            return

        self._search_placeholder_active = False
        self._search_current_page()

    def _search_current_page(self) -> None:
        self.text.tag_remove("search_match", "1.0", "end")
        self.text.tag_remove("search_active", "1.0", "end")
        self._search_match_starts = []
        self._active_search_match = -1

        query = "" if self._search_placeholder_active else self.search_text.get()
        if not query:
            self.status.set("Ready")
            return

        start = "1.0"
        while True:
            match_start = self.text.search(query, start, stopindex="end", nocase=True)
            if not match_start:
                break

            match_end = f"{match_start}+{len(query)}c"
            self.text.tag_add("search_match", match_start, match_end)
            self._search_match_starts.append(match_start)
            start = match_end

        if not self._search_match_starts:
            self.status.set("No matches")
            return

        self._active_search_match = 0
        self._show_active_search_match()

    def _next_search_match(self) -> None:
        if not self._search_match_starts:
            self._search_current_page()
            return

        self._active_search_match = (self._active_search_match + 1) % len(self._search_match_starts)
        self._show_active_search_match()

    def _show_active_search_match(self) -> None:
        query = "" if self._search_placeholder_active else self.search_text.get()
        if not query or self._active_search_match < 0:
            return

        match_start = self._search_match_starts[self._active_search_match]
        match_end = f"{match_start}+{len(query)}c"
        self.text.tag_remove("search_active", "1.0", "end")
        self.text.tag_add("search_active", match_start, match_end)
        self.text.see(match_start)
        self.status.set(f"{self._active_search_match + 1}/{len(self._search_match_starts)}")

    def _add_page(self) -> None:
        self._save_current_page_text()
        page_number = len(self.pages) + 1
        self.pages.append({"title": f"Page {page_number}", "text": ""})
        self.current_page_index = len(self.pages) - 1
        self._load_current_page_text()
        self._save_state(show_status=True)

    def _previous_page(self) -> None:
        if self.current_page_index == 0:
            return

        self._save_current_page_text()
        self.current_page_index -= 1
        self._load_current_page_text()
        self._save_state(show_status=False)

    def _next_page(self) -> None:
        if self.current_page_index >= len(self.pages) - 1:
            return

        self._save_current_page_text()
        self.current_page_index += 1
        self._load_current_page_text()
        self._save_state(show_status=False)

    def _enable_capture_shield(self) -> None:
        if self.transparent_mode.get():
            return

        self.root.update_idletasks()
        remove_layered_window_style(get_capture_hwnd(self.root.winfo_id()))
        self.root.update_idletasks()

        ok, message = set_capture_exclusion(self.root.winfo_id(), True)
        self.status.set("Private mode on" if ok else "Private mode failed")
        if not ok:
            messagebox.showwarning("Private mode", message)
            return

    def _on_modified(self, _event: tk.Event) -> None:
        if self.text.edit_modified():
            self.status.set("Editing")
            self.text.edit_modified(False)
            if self.search_text.get() and not self._search_placeholder_active:
                self._search_current_page()
            if self._save_after_id:
                self.root.after_cancel(self._save_after_id)
            self._save_after_id = self.root.after(450, lambda: self._save_state(show_status=False))

    def _load_state(self) -> None:
        if not STATE_FILE.exists():
            self._load_current_page_text()
            self.status.set("Ready")
            return

        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self.status.set("Ready")
            return

        raw_pages = data.get("pages")
        if isinstance(raw_pages, list) and raw_pages:
            self.pages = []
            for index, page in enumerate(raw_pages, start=1):
                if isinstance(page, dict):
                    self.pages.append(
                        {
                            "title": str(page.get("title") or f"Page {index}"),
                            "text": str(page.get("text") or ""),
                        }
                    )
        else:
            self.pages = [{"title": "Page 1", "text": str(data.get("text", ""))}]

        if not self.pages:
            self.pages = [DEFAULT_PAGE.copy()]

        requested_page = data.get("current_page_index", 0)
        self.current_page_index = min(max(int(requested_page), 0), len(self.pages) - 1)
        self.color_name.set(data.get("color", "Yellow") if data.get("color") in COLORS else "Yellow")
        self.opacity.set(float(data.get("opacity", 0.96)))
        self.always_on_top.set(bool(data.get("always_on_top", True)))
        geometry = data.get("geometry")
        if isinstance(geometry, str) and geometry:
            self.root.geometry(geometry)
        self._load_current_page_text()
        self.status.set("Loaded")

    def _save_state(self, show_status: bool) -> None:
        self._save_current_page_text()
        APP_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "pages": self.pages,
            "current_page_index": self.current_page_index,
            "color": self.color_name.get(),
            "opacity": self.opacity.get(),
            "always_on_top": self.always_on_top.get(),
            "geometry": self.root.geometry(),
        }
        STATE_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        if show_status:
            self.status.set("Saved")

    def _close(self) -> None:
        self._save_state(show_status=False)
        set_capture_exclusion(self.root.winfo_id(), False)
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    StickyNoteApp().run()
