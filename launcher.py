"""Native Windows launcher - tabbed UI for CSV upload or live GDP fetch."""
import os
import subprocess
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from dotenv import dotenv_values, set_key

BASE_DIR   = Path(__file__).parent
ENV_FILE   = BASE_DIR / ".env"
INITIAL_DIR = r"C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate"
PYTHON     = str(BASE_DIR / ".venv" / "Scripts" / "python.exe")


def _load_env() -> dict:
    return dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}


def _save_env_key(key: str, value: str):
    set_key(str(ENV_FILE), key, value)


class RDCAnalyzerApp:
    """Tabbed launcher: CSV upload  |  Live GDP fetch."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("RDC Fill Rate Analyzer - DC 6070")
        self.root.geometry("700x560")
        self.root.resizable(False, False)
        self.root.configure(bg="#0053e2")
        self.root.eval("tk::PlaceWindow . center")

        self.selected_files: list[str] = []
        self.status = tk.StringVar(value="")

        env = _load_env()
        self.sectoken_var  = tk.StringVar(value=env.get("SSOTOKEN", ""))
        self.dc_var        = tk.StringVar(value=env.get("DC_NUMBER", "6070"))
        self.start_var     = tk.StringVar(value="2026-03-14")
        self.end_var       = tk.StringVar(value="2026-03-20")

        self._build_header()
        self._build_notebook()
        self._build_footer()

    # ------------------------------------------------------------------
    # Layout builders
    # ------------------------------------------------------------------

    def _build_header(self):
        hdr = tk.Frame(self.root, bg="#0053e2", pady=14)
        hdr.pack(fill="x")
        tk.Label(hdr, text="RDC Fill Rate Analyzer",
                 font=("Arial", 18, "bold"), bg="#0053e2", fg="white").pack()
        tk.Label(hdr, text="DC 6070 - End2End Fill Rate Exception Analysis",
                 font=("Arial", 10), bg="#0053e2", fg="#b3d1ff").pack()

    def _build_notebook(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook",        background="#0053e2", borderwidth=0)
        style.configure("TNotebook.Tab",    background="#0047c7", foreground="white",
                        padding=[16, 6], font=("Arial", 10, "bold"))
        style.map("TNotebook.Tab",
                  background=[("selected", "white")],
                  foreground=[("selected", "#0053e2")])

        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=0, pady=0)

        # Tab 1 - CSV
        csv_frame = tk.Frame(nb, bg="white")
        nb.add(csv_frame, text="  Upload CSV  ")
        self._build_csv_tab(csv_frame)

        # Tab 2 - GDP
        gdp_frame = tk.Frame(nb, bg="white")
        nb.add(gdp_frame, text="  Fetch from GDP  ")
        self._build_gdp_tab(gdp_frame)

    def _build_footer(self):
        foot = tk.Frame(self.root, bg="#0053e2", pady=6)
        foot.pack(fill="x", side="bottom")
        tk.Label(foot, textvariable=self.status,
                 font=("Arial", 9), bg="#0053e2", fg="#b3d1ff",
                 wraplength=680).pack()

    # ------------------------------------------------------------------
    # CSV Tab
    # ------------------------------------------------------------------

    def _build_csv_tab(self, parent: tk.Frame):
        p = tk.Frame(parent, bg="white", padx=24, pady=20)
        p.pack(fill="both", expand=True)

        tk.Label(p, text="Select one or more GDP export CSV files:",
                 font=("Arial", 10, "bold"), bg="white", fg="#3d3d3d").pack(anchor="w", pady=(0, 8))

        # File list
        lf = tk.Frame(p, bg="white")
        lf.pack(fill="x", pady=(0, 6))
        sb = tk.Scrollbar(lf, orient="vertical")
        self.file_listbox = tk.Listbox(lf, height=6, font=("Arial", 9), fg="#3d3d3d",
                                       selectmode="extended", yscrollcommand=sb.set,
                                       relief="solid", bd=1)
        sb.config(command=self.file_listbox.yview)
        self.file_listbox.pack(side="left", fill="x", expand=True)
        sb.pack(side="right", fill="y")

        # Buttons
        br = tk.Frame(p, bg="white")
        br.pack(fill="x", pady=(0, 12))
        for text, cmd, bg, fg in [
            ("+ Add CSV File(s)", self._add_files,    "#ffc220", "#3d3d3d"),
            ("Remove Selected",   self._remove_files,  "#ea1100", "white"),
            ("Clear All",         self._clear_files,   "#bebebe", "#3d3d3d"),
        ]:
            tk.Button(br, text=text, font=("Arial", 10, "bold"), bg=bg, fg=fg,
                      activebackground="#002f85", activeforeground="white",
                      relief="flat", padx=12, pady=5, cursor="hand2",
                      command=cmd).pack(side="left", padx=(0, 6))

        self.csv_count_lbl = tk.Label(br, text="0 file(s)",
                                      font=("Arial", 9), bg="white", fg="#bebebe")
        self.csv_count_lbl.pack(side="right")

        # Tip
        tip = tk.Frame(p, bg="#e6f0ff", padx=10, pady=8)
        tip.pack(fill="x", pady=(0, 12))
        tk.Label(tip, bg="#e6f0ff", fg="#0053e2", font=("Arial", 8), justify="left",
                 wraplength=620,
                 text=("Tip: Load multiple CSVs together (e.g. 'RDC Fill Rate.csv' + "
                       "'Receipt Timing (Putaway, Drop, Live).csv'). "
                       "Duplicates are removed automatically.")).pack(anchor="w")

        # Analyze button + progress
        self.csv_btn = tk.Button(p, text="Analyze & Generate Report",
                                 font=("Arial", 12, "bold"), bg="#0053e2", fg="white",
                                 activebackground="#002f85", relief="flat",
                                 padx=20, pady=11, cursor="hand2",
                                 command=self._run_csv_analysis)
        self.csv_btn.pack(fill="x", pady=(0, 8))
        self.csv_progress = ttk.Progressbar(p, mode="indeterminate")
        self.csv_progress.pack(fill="x")

    # ------------------------------------------------------------------
    # GDP Tab
    # ------------------------------------------------------------------

    def _build_gdp_tab(self, parent: tk.Frame):
        p = tk.Frame(parent, bg="white", padx=24, pady=20)
        p.pack(fill="both", expand=True)

        # SSOTOKEN
        tk.Label(p, text="SSOTOKEN  (from GDP browser session):",
                 font=("Arial", 10, "bold"), bg="white", fg="#3d3d3d").pack(anchor="w")
        token_row = tk.Frame(p, bg="white")
        token_row.pack(fill="x", pady=(4, 4))
        self.token_entry = tk.Entry(token_row, textvariable=self.sectoken_var,
                                    font=("Arial", 9), show="*",
                                    relief="solid", bd=1)
        self.token_entry.pack(side="left", fill="x", expand=True, ipady=5)
        tk.Button(token_row, text="Show", font=("Arial", 9), relief="flat",
                  bg="#e0e0e0", padx=8, cursor="hand2",
                  command=self._toggle_token_visibility).pack(side="right", padx=(6, 0))

        # How-to link
        howto = tk.Frame(p, bg="#fff7e6", padx=10, pady=8)
        howto.pack(fill="x", pady=(0, 14))
        tk.Label(howto, bg="#fff7e6", fg="#995213", font=("Arial", 8),
                 justify="left", wraplength=630,
                 text=("How to get your SSOTOKEN:\n"
                       "1. Open gdp.walmart.com/supply-chain-obsl/table-view in your browser\n"
                       "2. Press F12 -> Network tab -> refresh the page\n"
                       "3. Click any request to api.obsl.walmart.com\n"
                       "4. In Request Headers, copy the value next to 'ssotoken'\n"
                       "5. Paste it above  (it saves automatically for next time)")).pack(anchor="w")

        # DC Number + Date range
        grid = tk.Frame(p, bg="white")
        grid.pack(fill="x", pady=(0, 14))

        fields = [
            ("DC Number",   self.dc_var,    0),
            ("Start Date (YYYY-MM-DD)", self.start_var, 1),
            ("End Date (YYYY-MM-DD)",   self.end_var,   2),
        ]
        for label, var, col in fields:
            tk.Label(grid, text=label, font=("Arial", 9, "bold"),
                     bg="white", fg="#3d3d3d").grid(row=0, column=col, sticky="w", padx=(0, 16))
            tk.Entry(grid, textvariable=var, font=("Arial", 10),
                     relief="solid", bd=1, width=18).grid(row=1, column=col, sticky="ew",
                                                           padx=(0, 16), ipady=4)

        # Fetch button + progress
        self.gdp_btn = tk.Button(p, text="Fetch from GDP & Generate Report",
                                 font=("Arial", 12, "bold"), bg="#0053e2", fg="white",
                                 activebackground="#002f85", relief="flat",
                                 padx=20, pady=11, cursor="hand2",
                                 command=self._run_gdp_fetch)
        self.gdp_btn.pack(fill="x", pady=(0, 8))
        self.gdp_progress = ttk.Progressbar(p, mode="indeterminate")
        self.gdp_progress.pack(fill="x")

    # ------------------------------------------------------------------
    # Token visibility toggle
    # ------------------------------------------------------------------

    def _toggle_token_visibility(self):
        cur = self.token_entry.cget("show")
        self.token_entry.config(show="" if cur == "*" else "*")

    # ------------------------------------------------------------------
    # CSV file management
    # ------------------------------------------------------------------

    def _add_files(self):
        initial = INITIAL_DIR if Path(INITIAL_DIR).exists() else str(Path.home())
        paths = filedialog.askopenfilenames(
            title="Select GDP Export CSV File(s)", initialdir=initial,
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")])
        for p in paths:
            if p not in self.selected_files:
                self.selected_files.append(p)
                self.file_listbox.insert(tk.END, Path(p).name)
        self._update_csv_count()

    def _remove_files(self):
        for i in reversed(list(self.file_listbox.curselection())):
            self.file_listbox.delete(i)
            self.selected_files.pop(i)
        self._update_csv_count()

    def _clear_files(self):
        self.file_listbox.delete(0, tk.END)
        self.selected_files.clear()
        self._update_csv_count()

    def _update_csv_count(self):
        n = len(self.selected_files)
        self.csv_count_lbl.config(text=f"{n} file(s)",
                                   fg="#2a8703" if n else "#bebebe")
        self.status.set(f"{n} file(s) ready." if n else "")

    # ------------------------------------------------------------------
    # CSV analysis
    # ------------------------------------------------------------------

    def _run_csv_analysis(self):
        if not self.selected_files:
            messagebox.showwarning("No Files", "Add at least one CSV file first!")
            return
        missing = [f for f in self.selected_files if not Path(f).exists()]
        if missing:
            messagebox.showerror("Not Found", "\n".join(missing))
            return
        self._lock(self.csv_btn, self.csv_progress, "Analyzing...")
        threading.Thread(target=self._csv_worker,
                         args=(list(self.selected_files),), daemon=True).start()

    def _csv_worker(self, paths: list[str]):
        try:
            self._set_status(f"Step 1/2: Analyzing {len(paths)} file(s)...")
            r = subprocess.run([PYTHON, str(BASE_DIR / "process_csv.py")] + paths,
                               capture_output=True, text=True, cwd=str(BASE_DIR))
            if r.returncode != 0:
                raise RuntimeError(r.stderr or r.stdout)

            self._set_status("Step 2/2: Generating report...")
            r2 = subprocess.run([PYTHON, str(BASE_DIR / "generate_report.py")],
                                capture_output=True, text=True, cwd=str(BASE_DIR))
            if r2.returncode != 0:
                raise RuntimeError(r2.stderr or r2.stdout)

            os.startfile(str(BASE_DIR / "rdc_fill_rate_report.html"))
            self.root.after(0, lambda: self._unlock(self.csv_btn, self.csv_progress,
                                                     "Analyze & Generate Report", "Done!"))
        except Exception as e:
            self.root.after(0, lambda err=str(e): self._error(
                self.csv_btn, self.csv_progress, "Analyze & Generate Report", err))

    # ------------------------------------------------------------------
    # GDP fetch
    # ------------------------------------------------------------------

    def _run_gdp_fetch(self):
        token = self.sectoken_var.get().strip()
        if not token:
            messagebox.showwarning("No Token",
                                   "Enter your SSOTOKEN first.\n\nSee the instructions above.")
            return

        # Save token + settings to .env
        _save_env_key("SSOTOKEN",  token)
        _save_env_key("DC_NUMBER", self.dc_var.get().strip())

        self._lock(self.gdp_btn, self.gdp_progress, "Fetching from GDP...")
        threading.Thread(target=self._gdp_worker, daemon=True).start()

    def _gdp_worker(self):
        try:
            self._set_status("Connecting to GDP API...")
            r = subprocess.run(
                [PYTHON, str(BASE_DIR / "fetch_gdp.py"),
                 "--token",    self.sectoken_var.get().strip(),
                 "--dc",       self.dc_var.get().strip(),
                 "--start",    self.start_var.get().strip(),
                 "--end",      self.end_var.get().strip()],
                capture_output=True, text=True, cwd=str(BASE_DIR)
            )
            if r.returncode != 0:
                raise RuntimeError(r.stderr or r.stdout)

            self._set_status("Generating report...")
            r2 = subprocess.run([PYTHON, str(BASE_DIR / "generate_report.py")],
                                capture_output=True, text=True, cwd=str(BASE_DIR))
            if r2.returncode != 0:
                raise RuntimeError(r2.stderr or r2.stdout)

            os.startfile(str(BASE_DIR / "rdc_fill_rate_report.html"))
            self.root.after(0, lambda: self._unlock(
                self.gdp_btn, self.gdp_progress,
                "Fetch from GDP & Generate Report", "Done! Report opened."))
        except Exception as e:
            self.root.after(0, lambda err=str(e): self._error(
                self.gdp_btn, self.gdp_progress,
                "Fetch from GDP & Generate Report", err))

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------

    def _set_status(self, msg: str):
        self.root.after(0, lambda: self.status.set(msg))

    def _lock(self, btn, bar, label):
        btn.config(state="disabled", text=label)
        bar.start(10)

    def _unlock(self, btn, bar, label, status_msg):
        bar.stop()
        btn.config(state="normal", text=label)
        self.status.set(status_msg)
        messagebox.showinfo("Done!", status_msg)

    def _error(self, btn, bar, label, msg):
        bar.stop()
        btn.config(state="normal", text=label)
        self.status.set(f"Error: {msg[:100]}")
        messagebox.showerror("Error", f"{msg[:500]}")


def main():
    root = tk.Tk()
    RDCAnalyzerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
