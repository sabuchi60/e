#!/usr/bin/env python3
"""Simple Reddit account ban checker with a Tkinter UI."""

from __future__ import annotations

import json
import threading
import tkinter as tk
from tkinter import ttk
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


def fetch_url(url: str) -> tuple[int | None, str]:
    req = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(req, timeout=15) as resp:
            return resp.getcode(), resp.read().decode("utf-8", errors="ignore")
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore") if exc.fp else ""
        return exc.code, body
    except URLError as exc:
        return None, f"NETWORK_ERROR: {exc}"


def detect_status(username: str) -> str:
    about_url = f"https://www.reddit.com/user/{username}/about.json"
    status_code, body = fetch_url(about_url)

    if status_code is None:
        return "ошибка сети"

    if status_code == 200:
        try:
            payload = json.loads(body)
            is_suspended = bool(payload.get("data", {}).get("is_suspended", False))
            if is_suspended:
                return "забанен/саспенд"
            return "активен"
        except json.JSONDecodeError:
            # Fallback to HTML marker detection below.
            pass

    pages_to_probe = [
        f"https://www.reddit.com/user/{username}/",
        f"https://old.reddit.com/user/{username}/",
    ]

    suspended_markers = (
        "this account has been suspended",
        "account suspended",
        "\"is_suspended\":true",
    )
    not_found_markers = (
        "sorry, nobody on reddit goes by that name",
        "page not found",
        "user doesn't exist",
        "user does not exist",
    )

    saw_not_found_signal = status_code == 404

    for page_url in pages_to_probe:
        page_code, html = fetch_url(page_url)
        if page_code is None:
            continue

        text = html.lower()

        if any(marker in text for marker in suspended_markers):
            return "забанен/саспенд"

        if page_code == 404 or any(marker in text for marker in not_found_markers):
            saw_not_found_signal = True

    if saw_not_found_signal:
        # For Reddit users, 404 often means deleted/suspended/shadow-banned account.
        return "забанен/саспенд"

    return "активен"


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Reddit Ban Checker")
        self.geometry("760x520")

        self._build_ui()

    def _build_ui(self) -> None:
        instruction = (
            "Вставь usernames (по одному на строку). "
            "Можно с префиксом u/ или @."
        )
        ttk.Label(self, text=instruction).pack(anchor="w", padx=12, pady=(12, 6))

        self.input_text = tk.Text(self, height=14, wrap="none")
        self.input_text.pack(fill="both", expand=True, padx=12)

        controls = ttk.Frame(self)
        controls.pack(fill="x", padx=12, pady=8)

        self.check_btn = ttk.Button(controls, text="Проверить", command=self.start_check)
        self.check_btn.pack(side="left")

        self.progress = ttk.Label(controls, text="Готово")
        self.progress.pack(side="left", padx=12)

        ttk.Label(self, text="Результат:").pack(anchor="w", padx=12)
        self.output_text = tk.Text(self, height=12, wrap="none", state="disabled")
        self.output_text.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def start_check(self) -> None:
        raw = self.input_text.get("1.0", "end").strip().splitlines()
        usernames = [self._normalize_username(line) for line in raw]
        usernames = [u for u in usernames if u]

        if not usernames:
            self._set_output("Нет валидных usernames для проверки.")
            return

        self.check_btn.config(state="disabled")
        self.progress.config(text="Проверка...")
        self._set_output("Проверяю, подожди...\n")

        worker = threading.Thread(target=self._check_users, args=(usernames,), daemon=True)
        worker.start()

    def _check_users(self, usernames: list[str]) -> None:
        rows: list[str] = []
        total = len(usernames)
        for i, username in enumerate(usernames, start=1):
            status = detect_status(username)
            rows.append(f"{username}: {status}")
            self.after(0, self.progress.config, {"text": f"{i}/{total}"})

        result = "\n".join(rows)
        self.after(0, self._finish_check, result)

    def _finish_check(self, result: str) -> None:
        self._set_output(result)
        self.check_btn.config(state="normal")
        self.progress.config(text="Готово")

    def _set_output(self, text: str) -> None:
        self.output_text.config(state="normal")
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", text)
        self.output_text.config(state="disabled")

    @staticmethod
    def _normalize_username(raw: str) -> str:
        username = raw.strip()
        if not username:
            return ""
        if username.startswith("u/"):
            username = username[2:]
        if username.startswith("@"):
            username = username[1:]
        return username.strip("/").strip()


if __name__ == "__main__":
    app = App()
    app.mainloop()
