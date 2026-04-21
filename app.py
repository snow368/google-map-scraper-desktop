import asyncio
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from city_generator import generate_city_files
from license_client import activate_license, validate_cached_license
from scraper_engine import ScraperConfig, ScraperRunner


class ScraperApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Map Scraper Desktop")
        self.geometry("980x700")

        self.log_queue: "queue.Queue[str]" = queue.Queue()
        self.runner: ScraperRunner | None = None
        self.worker_thread: threading.Thread | None = None

        self.state_var = tk.StringVar(value="WA")
        self.keyword_var = tk.StringVar(value="Tattoo Shops")
        self.maps_domain_var = tk.StringVar(value="www.google.com")
        self.city_file_var = tk.StringVar(value=r"D:\MyCrawler_System\01_Scraper\wa_cities.txt")
        self.output_dir_var = tk.StringVar(value=r"D:\MyCrawler_System\Data\Raw_Leads")
        self.cdp_var = tk.StringVar(value="http://127.0.0.1:9222")
        self.exclude_cdp_var = tk.BooleanVar(value=False)
        self.progress_var = tk.StringVar(value="Idle")
        self.license_key_var = tk.StringVar(value="")
        self.license_status_var = tk.StringVar(value="License check required")

        self._build_ui()
        self.after(200, self._drain_logs)
        self._gate_with_license()

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)

        frm = ttk.LabelFrame(root, text="Controls", padding=10)
        frm.pack(fill="x")

        def row(label: str, var: tk.Variable, r: int, width: int = 50):
            ttk.Label(frm, text=label, width=18).grid(row=r, column=0, sticky="w", pady=4)
            ttk.Entry(frm, textvariable=var, width=width).grid(row=r, column=1, sticky="ew", pady=4, padx=6)

        row("State (USPS)", self.state_var, 0, 12)
        row("Keyword", self.keyword_var, 1)
        row("Google Domain", self.maps_domain_var, 2)
        row("City File", self.city_file_var, 3)
        row("Output Dir", self.output_dir_var, 4)
        row("Chrome CDP URL", self.cdp_var, 5)

        ttk.Button(frm, text="Browse City File", command=self.pick_city_file).grid(row=3, column=2, padx=4)
        ttk.Button(frm, text="Browse Output Dir", command=self.pick_output_dir).grid(row=4, column=2, padx=4)

        ttk.Checkbutton(frm, text="Exclude CDP entries when generating city file", variable=self.exclude_cdp_var).grid(
            row=6, column=1, sticky="w", pady=6
        )

        btns = ttk.Frame(root)
        btns.pack(fill="x", pady=10)
        ttk.Button(btns, text="Generate City File", command=self.generate_city_file).pack(side="left", padx=4)
        ttk.Button(btns, text="Start Scraping", command=self.start_scraping).pack(side="left", padx=4)
        ttk.Button(btns, text="Pause", command=self.pause_scraping).pack(side="left", padx=4)
        ttk.Button(btns, text="Resume", command=self.resume_scraping).pack(side="left", padx=4)
        ttk.Button(btns, text="Stop", command=self.stop_scraping).pack(side="left", padx=4)

        status = ttk.LabelFrame(root, text="Status", padding=10)
        status.pack(fill="x")
        ttk.Label(status, textvariable=self.progress_var).pack(anchor="w")

        logs = ttk.LabelFrame(root, text="Logs", padding=10)
        logs.pack(fill="both", expand=True, pady=(10, 0))
        self.log_text = tk.Text(logs, wrap="word", height=20)
        self.log_text.pack(fill="both", expand=True)
        self.log_text.configure(state="disabled")
        self.main_root = root

    def _gate_with_license(self) -> None:
        if validate_cached_license():
            self.license_status_var.set("Licensed")
            return

        self.withdraw()
        dlg = tk.Toplevel(self)
        dlg.title("License Activation")
        dlg.geometry("520x220")
        dlg.resizable(False, False)
        dlg.protocol("WM_DELETE_WINDOW", self._close_app)
        dlg.transient(self)
        dlg.grab_set()

        box = ttk.Frame(dlg, padding=16)
        box.pack(fill="both", expand=True)
        ttk.Label(box, text="Enter activation key to unlock this app", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        ttk.Label(
            box,
            text="This key is bound to current device and verified online.",
            foreground="#666666",
        ).pack(anchor="w", pady=(4, 10))
        ttk.Entry(box, textvariable=self.license_key_var, width=56).pack(anchor="w", fill="x")
        ttk.Label(box, textvariable=self.license_status_var, foreground="#b00020").pack(anchor="w", pady=(8, 8))

        def on_activate() -> None:
            key = self.license_key_var.get().strip()
            if not key:
                self.license_status_var.set("Activation key is required.")
                return
            try:
                activate_license(key)
                self.license_status_var.set("Activation successful.")
                dlg.destroy()
                self.deiconify()
                self.lift()
                self.focus_force()
            except Exception as e:
                self.license_status_var.set(f"Activation failed: {e}")

        btns = ttk.Frame(box)
        btns.pack(anchor="e", fill="x", pady=(8, 0))
        ttk.Button(btns, text="Activate", command=on_activate).pack(side="right")
        ttk.Button(btns, text="Exit", command=self._close_app).pack(side="right", padx=(0, 8))

    def _close_app(self) -> None:
        self.destroy()

    def _log(self, msg: str) -> None:
        self.log_queue.put(msg)

    def _set_progress(self, text: str) -> None:
        self.log_queue.put(f"__PROGRESS__::{text}")

    def _drain_logs(self) -> None:
        while True:
            try:
                msg = self.log_queue.get_nowait()
            except queue.Empty:
                break
            if msg.startswith("__PROGRESS__::"):
                self.progress_var.set(msg.split("::", 1)[1])
            else:
                self.log_text.configure(state="normal")
                self.log_text.insert("end", msg + "\n")
                self.log_text.see("end")
                self.log_text.configure(state="disabled")
        self.after(200, self._drain_logs)

    def pick_city_file(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if path:
            self.city_file_var.set(path)

    def pick_output_dir(self) -> None:
        path = filedialog.askdirectory()
        if path:
            self.output_dir_var.set(path)

    def generate_city_file(self) -> None:
        state = self.state_var.get().strip().upper()
        out_dir = self.output_dir_var.get().strip()
        if not state:
            messagebox.showerror("Error", "State is required.")
            return

        def work():
            try:
                files = generate_city_files(
                    state=state,
                    out_dir=out_dir,
                    exclude_cdp=self.exclude_cdp_var.get(),
                    logger=self._log,
                )
                if state in files:
                    self.city_file_var.set(files[state])
                self._set_progress("City file generated.")
            except Exception as e:
                self._log(f"Generate city file failed: {e}")
                self._set_progress("Generate failed.")

        threading.Thread(target=work, daemon=True).start()

    def start_scraping(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            messagebox.showinfo("Info", "Scraper already running.")
            return
        cfg = ScraperConfig(
            keyword=self.keyword_var.get().strip() or "Tattoo Shops",
            city_file=self.city_file_var.get().strip(),
            output_dir=self.output_dir_var.get().strip(),
            maps_domain=self.maps_domain_var.get().strip() or "www.google.com",
            cdp_url=self.cdp_var.get().strip() or "http://127.0.0.1:9222",
        )
        self.runner = ScraperRunner(cfg, logger=self._log, progress_cb=self._set_progress)

        def work():
            self._set_progress("Running...")
            try:
                asyncio.run(self.runner.run())
            except Exception as e:
                self._log(f"Runner failed: {e}")
                self._set_progress("Failed.")

        self.worker_thread = threading.Thread(target=work, daemon=True)
        self.worker_thread.start()

    def pause_scraping(self) -> None:
        if self.runner:
            self.runner.request_pause()

    def resume_scraping(self) -> None:
        if self.runner:
            self.runner.request_resume()

    def stop_scraping(self) -> None:
        if self.runner:
            self.runner.request_stop()
            self._set_progress("Stopping...")


if __name__ == "__main__":
    ScraperApp().mainloop()
