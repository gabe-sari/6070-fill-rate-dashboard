"""Native Windows file picker launcher for RDC Fill Rate Analyzer."""
import sys
import os
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
import threading


class RDCAnalyzerApp:
    """Simple GUI launcher for RDC Fill Rate Analysis."""

    def __init__(self, root):
        self.root = root
        self.root.title("RDC Fill Rate Analyzer - DC 6070")
        self.root.geometry("600x400")
        self.root.resizable(False, False)
        self.root.configure(bg="#0053e2")

        # Center window
        self.root.eval('tk::PlaceWindow . center')

        self.csv_path = tk.StringVar()
        self.status = tk.StringVar(value="Select a CSV file to begin.")

        self._build_ui()

    def _build_ui(self):
        """Build the UI layout."""

        # Header
        header = tk.Frame(self.root, bg="#0053e2", pady=20)
        header.pack(fill="x")
        tk.Label(
            header,
            text="RDC Fill Rate Analyzer",
            font=("Arial", 18, "bold"),
            bg="#0053e2",
            fg="white"
        ).pack()
        tk.Label(
            header,
            text="DC 6070 - End2End Fill Rate Exception Analysis",
            font=("Arial", 10),
            bg="#0053e2",
            fg="#b3d1ff"
        ).pack()

        # Main content
        content = tk.Frame(self.root, bg="white", padx=30, pady=30)
        content.pack(fill="both", expand=True)

        # CSV File selection
        tk.Label(
            content,
            text="Select RDC Fill Rate CSV File:",
            font=("Arial", 11, "bold"),
            bg="white",
            fg="#3d3d3d"
        ).pack(anchor="w", pady=(0, 8))

        file_row = tk.Frame(content, bg="white")
        file_row.pack(fill="x", pady=(0, 20))

        self.file_entry = tk.Entry(
            file_row,
            textvariable=self.csv_path,
            font=("Arial", 9),
            fg="#3d3d3d",
            relief="solid",
            bd=1,
            state="readonly"
        )
        self.file_entry.pack(side="left", fill="x", expand=True, ipady=6)

        tk.Button(
            file_row,
            text="Browse...",
            font=("Arial", 10, "bold"),
            bg="#ffc220",
            fg="#3d3d3d",
            activebackground="#995213",
            activeforeground="white",
            relief="flat",
            padx=15,
            pady=6,
            cursor="hand2",
            command=self._browse_file
        ).pack(side="right", padx=(8, 0))

        # Analyze button
        self.analyze_btn = tk.Button(
            content,
            text="Analyze & Generate Report",
            font=("Arial", 12, "bold"),
            bg="#0053e2",
            fg="white",
            activebackground="#002f85",
            activeforeground="white",
            relief="flat",
            padx=20,
            pady=12,
            cursor="hand2",
            command=self._run_analysis
        )
        self.analyze_btn.pack(fill="x", pady=(0, 15))

        # Progress bar
        self.progress = ttk.Progressbar(
            content,
            mode="indeterminate"
        )
        self.progress.pack(fill="x", pady=(0, 10))

        # Status label
        tk.Label(
            content,
            textvariable=self.status,
            font=("Arial", 9),
            bg="white",
            fg="#3d3d3d",
            wraplength=500
        ).pack(anchor="w")

        # Footer tip
        tk.Label(
            content,
            text="Tip: Download CSV from GDP → gdp.walmart.com/supply-chain-obsl/table-view",
            font=("Arial", 8),
            bg="white",
            fg="#bebebe"
        ).pack(side="bottom", anchor="w")

    def _browse_file(self):
        """Open native file picker dialog."""
        initial_dir = (
            r"C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate"
            if Path(r"C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate").exists()
            else str(Path.home())
        )

        file_path = filedialog.askopenfilename(
            title="Select RDC Fill Rate CSV File",
            initialdir=initial_dir,
            filetypes=[
                ("CSV Files", "*.csv"),
                ("All Files", "*.*")
            ]
        )

        if file_path:
            self.csv_path.set(file_path)
            self.status.set(f"Ready to analyze: {Path(file_path).name}")

    def _run_analysis(self):
        """Run analysis in background thread."""
        csv_path = self.csv_path.get()

        if not csv_path:
            messagebox.showwarning(
                "No File Selected",
                "Please select a CSV file first!"
            )
            return

        if not Path(csv_path).exists():
            messagebox.showerror(
                "File Not Found",
                f"Cannot find file:\n{csv_path}"
            )
            return

        # Disable button & start progress
        self.analyze_btn.config(state="disabled", text="Analyzing...")
        self.progress.start(10)
        self.status.set("Processing CSV file... this may take a moment.")

        # Run in background thread so UI doesn't freeze
        thread = threading.Thread(
            target=self._analysis_worker,
            args=(csv_path,),
            daemon=True
        )
        thread.start()

    def _analysis_worker(self, csv_path: str):
        """Background worker - runs the analysis pipeline."""
        try:
            # Run process_csv.py
            self.root.after(0, lambda: self.status.set("Step 1/2: Analyzing CSV data..."))

            base_dir = Path(__file__).parent
            python = str(base_dir / ".venv" / "Scripts" / "python.exe")

            result = subprocess.run(
                [python, str(base_dir / "process_csv.py"), csv_path],
                capture_output=True, text=True, cwd=str(base_dir)
            )

            if result.returncode != 0:
                raise RuntimeError(result.stderr)

            # Generate HTML report
            self.root.after(0, lambda: self.status.set("Step 2/2: Generating HTML report..."))

            result2 = subprocess.run(
                [python, str(base_dir / "generate_report.py")],
                capture_output=True, text=True, cwd=str(base_dir)
            )

            if result2.returncode != 0:
                raise RuntimeError(result2.stderr)

            # Open report in browser
            report_path = base_dir / "rdc_fill_rate_report.html"
            os.startfile(str(report_path))

            self.root.after(0, self._on_success)

        except Exception as e:
            self.root.after(0, lambda: self._on_error(str(e)))

    def _on_success(self):
        """Called on successful analysis."""
        self.progress.stop()
        self.analyze_btn.config(state="normal", text="Analyze & Generate Report")
        self.status.set("Done! Report opened in your browser.")
        messagebox.showinfo(
            "Analysis Complete!",
            "Analysis complete!\nYour report has been opened in the browser."
        )

    def _on_error(self, error_msg: str):
        """Called on error."""
        self.progress.stop()
        self.analyze_btn.config(state="normal", text="Analyze & Generate Report")
        self.status.set(f"Error: {error_msg[:100]}")
        messagebox.showerror("Analysis Failed", f"Error during analysis:\n{error_msg[:300]}")


def main():
    root = tk.Tk()
    app = RDCAnalyzerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
