"""Native Windows file picker launcher for RDC Fill Rate Analyzer."""
import os
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
import threading


INITIAL_DIR = r"C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate"


class RDCAnalyzerApp:
    """GUI launcher for RDC Fill Rate Analysis - supports multiple CSV files."""

    def __init__(self, root):
        self.root = root
        self.root.title("RDC Fill Rate Analyzer - DC 6070")
        self.root.geometry("680x520")
        self.root.resizable(False, False)
        self.root.configure(bg="#0053e2")
        self.root.eval('tk::PlaceWindow . center')

        # List of selected CSV file paths
        self.selected_files = []
        self.status = tk.StringVar(value="Add one or more CSV files to begin.")
        self._build_ui()

    def _build_ui(self):
        """Build the UI layout."""
        # --- Header ---
        header = tk.Frame(self.root, bg="#0053e2", pady=18)
        header.pack(fill="x")
        tk.Label(header, text="RDC Fill Rate Analyzer",
                 font=("Arial", 18, "bold"), bg="#0053e2", fg="white").pack()
        tk.Label(header, text="DC 6070 - End2End Fill Rate Exception Analysis",
                 font=("Arial", 10), bg="#0053e2", fg="#b3d1ff").pack()

        # --- Content ---
        content = tk.Frame(self.root, bg="white", padx=28, pady=22)
        content.pack(fill="both", expand=True)

        # Instructions
        tk.Label(content,
                 text="Select one or more CSV files from GDP (e.g. RDC Fill Rate, Putaway SLA, Unload SLA):",
                 font=("Arial", 10, "bold"), bg="white", fg="#3d3d3d",
                 wraplength=620, justify="left").pack(anchor="w", pady=(0, 8))

        # File list box + scrollbar
        list_frame = tk.Frame(content, bg="white")
        list_frame.pack(fill="x", pady=(0, 8))

        scrollbar = tk.Scrollbar(list_frame, orient="vertical")
        self.file_listbox = tk.Listbox(
            list_frame, height=6, font=("Arial", 9),
            fg="#3d3d3d", selectmode="extended",
            yscrollcommand=scrollbar.set,
            relief="solid", bd=1
        )
        scrollbar.config(command=self.file_listbox.yview)
        self.file_listbox.pack(side="left", fill="x", expand=True)
        scrollbar.pack(side="right", fill="y")

        # File action buttons
        btn_row = tk.Frame(content, bg="white")
        btn_row.pack(fill="x", pady=(0, 16))

        tk.Button(btn_row, text="+ Add CSV File(s)",
                  font=("Arial", 10, "bold"),
                  bg="#ffc220", fg="#3d3d3d",
                  activebackground="#995213", activeforeground="white",
                  relief="flat", padx=14, pady=6, cursor="hand2",
                  command=self._add_files).pack(side="left", padx=(0, 8))

        tk.Button(btn_row, text="Remove Selected",
                  font=("Arial", 10),
                  bg="#ea1100", fg="white",
                  activebackground="#b30e00", activeforeground="white",
                  relief="flat", padx=14, pady=6, cursor="hand2",
                  command=self._remove_selected).pack(side="left", padx=(0, 8))

        tk.Button(btn_row, text="Clear All",
                  font=("Arial", 10),
                  bg="#bebebe", fg="#3d3d3d",
                  relief="flat", padx=14, pady=6, cursor="hand2",
                  command=self._clear_files).pack(side="left")

        # File count label
        self.file_count_label = tk.Label(
            btn_row, text="0 file(s) selected",
            font=("Arial", 9), bg="white", fg="#bebebe"
        )
        self.file_count_label.pack(side="right")

        # Tip box
        tip_frame = tk.Frame(content, bg="#e6f0ff", padx=10, pady=8,
                             relief="flat", bd=0)
        tip_frame.pack(fill="x", pady=(0, 14))
        tk.Label(tip_frame,
                 text=("Tip: You can add multiple CSVs at once - e.g. select both "
                       "'RDC Fill Rate.csv' AND 'Putaway SLA.csv'. "
                       "The app will combine and deduplicate them automatically."),
                 font=("Arial", 8), bg="#e6f0ff", fg="#0053e2",
                 wraplength=600, justify="left").pack(anchor="w")

        # Analyze button
        self.analyze_btn = tk.Button(
            content, text="Analyze & Generate Report",
            font=("Arial", 12, "bold"),
            bg="#0053e2", fg="white",
            activebackground="#002f85", activeforeground="white",
            relief="flat", padx=20, pady=12, cursor="hand2",
            command=self._run_analysis
        )
        self.analyze_btn.pack(fill="x", pady=(0, 10))

        # Progress bar
        self.progress = ttk.Progressbar(content, mode="indeterminate")
        self.progress.pack(fill="x", pady=(0, 8))

        # Status
        tk.Label(content, textvariable=self.status,
                 font=("Arial", 9), bg="white", fg="#3d3d3d",
                 wraplength=600).pack(anchor="w")

        # Footer
        tk.Label(content,
                 text="Source: gdp.walmart.com/supply-chain-obsl/table-view",
                 font=("Arial", 8), bg="white", fg="#bebebe"
                 ).pack(side="bottom", anchor="w")

    # ------------------------------------------------------------------
    # File management
    # ------------------------------------------------------------------

    def _add_files(self):
        """Open multi-select file picker."""
        initial = INITIAL_DIR if Path(INITIAL_DIR).exists() else str(Path.home())
        paths = filedialog.askopenfilenames(
            title="Select GDP CSV File(s)",
            initialdir=initial,
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")]
        )
        for p in paths:
            if p not in self.selected_files:
                self.selected_files.append(p)
                self.file_listbox.insert(tk.END, Path(p).name)
        self._update_file_count()

    def _remove_selected(self):
        """Remove highlighted entries from the list."""
        selected_indices = list(self.file_listbox.curselection())
        for i in reversed(selected_indices):
            self.file_listbox.delete(i)
            self.selected_files.pop(i)
        self._update_file_count()

    def _clear_files(self):
        self.file_listbox.delete(0, tk.END)
        self.selected_files.clear()
        self._update_file_count()

    def _update_file_count(self):
        n = len(self.selected_files)
        self.file_count_label.config(
            text=f"{n} file(s) selected",
            fg="#2a8703" if n > 0 else "#bebebe"
        )
        if n > 0:
            self.status.set(f"Ready: {n} file(s) loaded. Click Analyze to generate report.")
        else:
            self.status.set("Add one or more CSV files to begin.")

    # ------------------------------------------------------------------
    # Analysis
    # ------------------------------------------------------------------

    def _run_analysis(self):
        """Validate then kick off background analysis thread."""
        if not self.selected_files:
            messagebox.showwarning("No Files", "Please add at least one CSV file!")
            return

        missing = [f for f in self.selected_files if not Path(f).exists()]
        if missing:
            messagebox.showerror("File Not Found",
                                 "Cannot find:\n" + "\n".join(missing))
            return

        self.analyze_btn.config(state="disabled", text="Analyzing...")
        self.progress.start(10)
        self.status.set("Processing CSV files... please wait.")

        threading.Thread(
            target=self._analysis_worker,
            args=(list(self.selected_files),),
            daemon=True
        ).start()

    def _analysis_worker(self, csv_paths: list):
        """Background thread: run process_csv + generate_report."""
        try:
            base_dir = Path(__file__).parent
            python = str(base_dir / ".venv" / "Scripts" / "python.exe")

            # Step 1 - process all CSVs
            self.root.after(0, lambda: self.status.set(
                f"Step 1/2: Analyzing {len(csv_paths)} CSV file(s)..."
            ))
            result = subprocess.run(
                [python, str(base_dir / "process_csv.py")] + csv_paths,
                capture_output=True, text=True, cwd=str(base_dir)
            )
            if result.returncode != 0:
                raise RuntimeError(result.stderr or result.stdout)

            # Step 2 - generate HTML report
            self.root.after(0, lambda: self.status.set(
                "Step 2/2: Generating HTML report..."
            ))
            result2 = subprocess.run(
                [python, str(base_dir / "generate_report.py")],
                capture_output=True, text=True, cwd=str(base_dir)
            )
            if result2.returncode != 0:
                raise RuntimeError(result2.stderr or result2.stdout)

            # Open report
            report_path = base_dir / "rdc_fill_rate_report.html"
            os.startfile(str(report_path))
            self.root.after(0, self._on_success)

        except Exception as e:
            self.root.after(0, lambda err=str(e): self._on_error(err))

    def _on_success(self):
        self.progress.stop()
        self.analyze_btn.config(state="normal", text="Analyze & Generate Report")
        self.status.set("Done! Report opened in your browser.")
        messagebox.showinfo("Done!", "Analysis complete! Report opened in browser.")

    def _on_error(self, msg: str):
        self.progress.stop()
        self.analyze_btn.config(state="normal", text="Analyze & Generate Report")
        self.status.set(f"Error: {msg[:120]}")
        messagebox.showerror("Analysis Failed", f"Error:\n{msg[:400]}")


def main():
    root = tk.Tk()
    RDCAnalyzerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
