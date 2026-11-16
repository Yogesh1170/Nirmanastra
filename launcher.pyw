"""Simple Windows GUI for starting and opening the local Nirmanastra dashboard."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tkinter as tk
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk


PROJECT_DIR = Path(__file__).resolve().parent
DASHBOARD_URL = "http://127.0.0.1:8501"
HEALTH_URL = f"{DASHBOARD_URL}/_stcore/health"
ENV_PYTHON = PROJECT_DIR / ".venv" / "Scripts" / "python.exe"
SERVER_LOG = PROJECT_DIR / "reports" / "dashboard_server.log"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def usable_python(candidate: Path) -> bool:
    """Return True only when an interpreter exists and can actually start."""
    if not candidate.is_file():
        return False
    try:
        result = subprocess.run(
            [str(candidate), "-c", "import sys; print(sys.executable)"],
            cwd=PROJECT_DIR,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def dashboard_python() -> Path | None:
    """Prefer the project environment, then the interpreter running launcher."""
    if usable_python(ENV_PYTHON):
        return ENV_PYTHON
    current = Path(sys.executable)
    if usable_python(current):
        return current
    for command in ("python.exe", "python"):
        found = shutil.which(command)
        if found and usable_python(Path(found)):
            return Path(found)
    return None


def streamlit_available(python: Path) -> bool:
    try:
        result = subprocess.run(
            [str(python), "-c", "import streamlit"],
            cwd=PROJECT_DIR,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=8,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


class NirmanastraLauncher:
    def __init__(self, window: tk.Tk) -> None:
        self.window = window
        self.window.title("Nirmanastra Launcher")
        self.window.geometry("760x620")
        self.window.minsize(700, 560)
        self.window.configure(bg="#f2f5fa")

        self.server_process: subprocess.Popen[bytes] | None = None
        self.start_deadline = 0.0
        self.startup_poll_active = False

        self._build_style()
        self._build_window()
        self._set_server_status()
        self.window.after(2500, self._refresh_status)

    def _build_style(self) -> None:
        style = ttk.Style(self.window)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#f2f5fa")
        style.configure("Card.TFrame", background="#ffffff")
        style.configure("TLabel", background="#f2f5fa", foreground="#142943", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 21, "bold"), foreground="#ffffff", background="#183657")
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10), foreground="#d9e6f5", background="#183657")
        style.configure("Section.TLabel", font=("Segoe UI", 12, "bold"), foreground="#142943", background="#ffffff")
        style.configure("Muted.TLabel", font=("Segoe UI", 9), foreground="#66758a", background="#ffffff")

    def _build_window(self) -> None:
        shell = ttk.Frame(self.window, padding=18)
        shell.pack(fill="both", expand=True)

        hero = tk.Frame(shell, bg="#183657", padx=22, pady=18)
        hero.pack(fill="x")
        ttk.Label(hero, text="NIRMANASTRA", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            hero,
            text="District needs · Gujarat school + medical facility review",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        status_card = ttk.Frame(shell, style="Card.TFrame", padding=18)
        status_card.pack(fill="x", pady=(14, 10))
        status_row = ttk.Frame(status_card, style="Card.TFrame")
        status_row.pack(fill="x")
        ttk.Label(status_row, text="Dashboard status", style="Section.TLabel").pack(side="left")
        self.status_label = tk.Label(
            status_row,
            text="Checking…",
            bg="#e9eef5",
            fg="#44546a",
            font=("Segoe UI", 9, "bold"),
            padx=11,
            pady=5,
        )
        self.status_label.pack(side="right")
        ttk.Label(
            status_card,
            text="Local address: 127.0.0.1:8501 · 34 districts · road data partial",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(9, 0))

        controls = ttk.Frame(shell, style="Card.TFrame", padding=18)
        controls.pack(fill="x", pady=(0, 10))
        ttk.Label(controls, text="Run and view", style="Section.TLabel").pack(anchor="w", pady=(0, 12))

        button_row = tk.Frame(controls, bg="#ffffff")
        button_row.pack(fill="x")
        self.start_button = self._button(button_row, "Start dashboard", self.start_dashboard, "#1b8a83")
        self.start_button.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.open_button = self._button(button_row, "Open dashboard", self.open_dashboard, "#3469a8")
        self.open_button.pack(side="left", fill="x", expand=True, padx=8)
        self.stop_button = self._button(button_row, "Stop my server", self.stop_dashboard, "#758398")
        self.stop_button.pack(side="left", fill="x", expand=True, padx=(8, 0))

        project_card = ttk.Frame(shell, style="Card.TFrame", padding=18)
        project_card.pack(fill="x", pady=(0, 10))
        ttk.Label(project_card, text="Project files", style="Section.TLabel").pack(anchor="w", pady=(0, 11))
        project_row = tk.Frame(project_card, bg="#ffffff")
        project_row.pack(fill="x")
        self._button(project_row, "Open project folder", self.open_project_folder, "#60748e").pack(side="left", padx=(0, 8))
        self._button(project_row, "Open README", self.open_readme, "#60748e").pack(side="left", padx=8)
        self._button(project_row, "Open server log", self.open_log, "#60748e").pack(side="left", padx=8)

        log_card = ttk.Frame(shell, style="Card.TFrame", padding=18)
        log_card.pack(fill="both", expand=True)
        ttk.Label(log_card, text="Activity", style="Section.TLabel").pack(anchor="w", pady=(0, 8))
        self.log_box = tk.Text(
            log_card,
            height=7,
            wrap="word",
            bg="#f7f9fc",
            fg="#273a52",
            relief="flat",
            font=("Consolas", 9),
            padx=10,
            pady=8,
            state="disabled",
        )
        self.log_box.pack(fill="both", expand=True)
        self._log("Ready. Start the dashboard to open the district explorer in your browser.")
        self._log("The map marks the old Banaskantha boundary as unassigned; no boundary or data split is guessed.")

        footer = ttk.Label(
            shell,
            text="Relative gaps are indicator-specific signals for review, not adequacy ratings.",
            style="Muted.TLabel",
        )
        footer.pack(anchor="w", pady=(9, 0))

    @staticmethod
    def _button(parent: tk.Widget, text: str, command, color: str) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=color,
            fg="white",
            activebackground=color,
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=10,
            bd=0,
        )

    def _log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"{timestamp}  {message}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    @staticmethod
    def _server_is_healthy() -> bool:
        try:
            with urllib.request.urlopen(HEALTH_URL, timeout=0.8) as response:
                return response.status == 200 and response.read().decode("utf-8", errors="replace").strip() == "ok"
        except (OSError, urllib.error.URLError):
            return False

    def _set_status(self, text: str, *, running: bool = False, starting: bool = False) -> None:
        if running:
            background, foreground = "#dff4e9", "#176b4b"
        elif starting:
            background, foreground = "#fff1d5", "#8a5b00"
        else:
            background, foreground = "#e9eef5", "#44546a"
        self.status_label.configure(text=text, bg=background, fg=foreground)
        self.stop_button.configure(state="normal" if self.server_process and self.server_process.poll() is None else "disabled")
        self.open_button.configure(state="normal" if running else "disabled")

    def _set_server_status(self) -> None:
        if self._server_is_healthy():
            if self.server_process and self.server_process.poll() is None:
                self._set_status("RUNNING · launched here", running=True)
            else:
                self._set_status("RUNNING · already available", running=True)
        elif self.server_process and self.server_process.poll() is None:
            self._set_status("STARTING", starting=True)
        else:
            self._set_status("STOPPED")

    def _refresh_status(self) -> None:
        if not self.window.winfo_exists():
            return
        if self.server_process and self.server_process.poll() is not None:
            code = self.server_process.returncode
            self.server_process = None
            self._log(f"Dashboard server exited (code {code}). See the server log for details.")
        self._set_server_status()
        self.window.after(2500, self._refresh_status)

    def start_dashboard(self) -> None:
        if self._server_is_healthy():
            self._log("Dashboard is already running; opening it in your browser.")
            self.open_dashboard()
            self._set_server_status()
            return
        if self.server_process and self.server_process.poll() is None:
            self._log("Dashboard is still starting.")
            return
        python = dashboard_python()
        if python is None:
            messagebox.showerror(
                "Python environment not found",
                "No working Python interpreter was found. Open README.md and recreate the project environment.",
                parent=self.window,
            )
            return
        if not streamlit_available(python):
            stale_note = " The existing .venv is stale and must be recreated." if ENV_PYTHON.exists() and not usable_python(ENV_PYTHON) else ""
            messagebox.showerror(
                "Dashboard dependencies are missing",
                f"Streamlit is not installed for {python}.{stale_note}\n\nRun: py -m venv .venv, then .venv\\Scripts\\python -m pip install -r requirements.txt",
                parent=self.window,
            )
            return

        SERVER_LOG.parent.mkdir(parents=True, exist_ok=True)
        try:
            with SERVER_LOG.open("a", encoding="utf-8", buffering=1) as log:
                self.server_process = subprocess.Popen(
                    [
                        str(python), "-m", "streamlit", "run", str(PROJECT_DIR / "app.py"),
                        "--server.headless", "true",
                        "--server.port", "8501",
                        "--server.address", "127.0.0.1",
                        "--browser.gatherUsageStats", "false",
                    ],
                    cwd=PROJECT_DIR,
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    creationflags=CREATE_NO_WINDOW,
                )
        except OSError as error:
            messagebox.showerror("Could not start dashboard", str(error), parent=self.window)
            return

        self.start_deadline = datetime.now().timestamp() + 35
        self.startup_poll_active = True
        self._set_status("STARTING", starting=True)
        self.start_button.configure(state="disabled")
        self._log(f"Starting Streamlit with {python} (process {self.server_process.pid}).")
        self.window.after(500, self._poll_startup)

    def _poll_startup(self) -> None:
        if not self.startup_poll_active:
            return
        if self._server_is_healthy():
            self.startup_poll_active = False
            self.start_button.configure(state="normal")
            self._set_status("RUNNING · launched here", running=True)
            self._log("Dashboard is ready. Opening the browser.")
            self.open_dashboard()
            return
        if not self.server_process or self.server_process.poll() is not None:
            self.startup_poll_active = False
            self.start_button.configure(state="normal")
            self._set_status("STOPPED")
            self._log("The dashboard process ended before it became ready. Open the server log for details.")
            messagebox.showerror("Dashboard did not start", f"See {SERVER_LOG}", parent=self.window)
            return
        if datetime.now().timestamp() > self.start_deadline:
            self.startup_poll_active = False
            self.start_button.configure(state="normal")
            self._set_status("STARTING", starting=True)
            self._log("Startup is taking longer than expected. Check the server log; the process is still running.")
            return
        self.window.after(500, self._poll_startup)

    def open_dashboard(self) -> None:
        try:
            webbrowser.open_new_tab(DASHBOARD_URL)
            self._log(f"Opened {DASHBOARD_URL}")
        except OSError as error:
            self._log(f"Could not open the browser automatically: {error}")
            messagebox.showinfo("Open dashboard", f"Open this address in your browser:\n{DASHBOARD_URL}", parent=self.window)

    def stop_dashboard(self) -> None:
        process = self.server_process
        if process is None or process.poll() is not None:
            self._log("This launcher has no running dashboard process to stop.")
            self.server_process = None
            self._set_server_status()
            return
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=3)
        self.server_process = None
        self.startup_poll_active = False
        self.start_button.configure(state="normal")
        self._set_status("STOPPED")
        self._log("Stopped the dashboard server started by this launcher.")

    def open_project_folder(self) -> None:
        try:
            os.startfile(PROJECT_DIR)  # type: ignore[attr-defined]
        except OSError as error:
            messagebox.showerror("Could not open folder", str(error), parent=self.window)

    def open_readme(self) -> None:
        try:
            os.startfile(PROJECT_DIR / "README.md")  # type: ignore[attr-defined]
        except OSError as error:
            messagebox.showerror("Could not open README", str(error), parent=self.window)

    def open_log(self) -> None:
        if not SERVER_LOG.exists():
            messagebox.showinfo("Server log", "The dashboard has not written a server log yet.", parent=self.window)
            return
        try:
            os.startfile(SERVER_LOG)  # type: ignore[attr-defined]
        except OSError as error:
            messagebox.showerror("Could not open server log", str(error), parent=self.window)


def main() -> None:
    if sys.platform != "win32":
        raise SystemExit("The Nirmanastra launcher is intended for Windows.")
    window = tk.Tk()
    NirmanastraLauncher(window)
    window.mainloop()


if __name__ == "__main__":
    main()
