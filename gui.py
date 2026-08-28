import sys
import threading
import traceback
from pathlib import Path
from tkinter import Tk, StringVar, BooleanVar, filedialog, messagebox
from tkinter.scrolledtext import ScrolledText
from tkinter.ttk import Button, Checkbutton, Combobox, Entry, Frame, Label, LabelFrame

from pdf2epub_ocr import config
from pdf2epub_ocr.pdf_utils import parse_page_spec
from pdf2epub_ocr.pipeline import convert_pdf_to_epub


class TextRedirector:
    def __init__(self, widget):
        self.widget = widget

    def write(self, string):
        self.widget.after(0, self._append, string)

    def _append(self, string):
        self.widget.configure(state="normal")
        self.widget.insert("end", string)
        self.widget.see("end")
        self.widget.configure(state="disabled")

    def flush(self):
        pass


class App:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF to EPUB OCR Converter (Advanced)")
        self.root.geometry("860x740")

        self.input_path = StringVar()
        self.output_path = StringVar()
        self.lang = StringVar(value=config.DEFAULT_LANGUAGE)
        self.source_var = StringVar(value="auto")
        self.dpi_var = StringVar(value=str(config.OCR_DPI))
        self.conf_var = StringVar(value=str(config.MIN_CONFIDENCE))
        self.pages_var = StringVar(value="")
        self.ocr_report_var = StringVar(value=config.OCR_REPORT)
        self.workers_var = StringVar(value=str(getattr(config, "OCR_WORKERS", 4)))
        self.auto_correct_var = BooleanVar(value=False)
        self.disable_spell_var = BooleanVar(value=False)

        main = Frame(root, padding=12)
        main.pack(fill="both", expand=True)

        basic = LabelFrame(main, text="Basic Settings", padding=10)
        basic.pack(fill="x", pady=5)

        Label(basic, text="Input PDF:").grid(row=0, column=0, sticky="w", pady=4)
        Entry(basic, textvariable=self.input_path, width=75).grid(
            row=0, column=1, padx=6, pady=4)
        Button(basic, text="Browse", command=self.choose_input).grid(
            row=0, column=2, pady=4)

        Label(basic, text="Output EPUB:").grid(row=1, column=0, sticky="w", pady=4)
        Entry(basic, textvariable=self.output_path, width=75).grid(
            row=1, column=1, padx=6, pady=4)
        Button(basic, text="Browse", command=self.choose_output).grid(
            row=1, column=2, pady=4)

        adv = LabelFrame(main, text="Advanced Settings", padding=10)
        adv.pack(fill="x", pady=5)

        Label(adv, text="Language:").grid(row=0, column=0, sticky="w", pady=4)
        Entry(adv, textvariable=self.lang, width=15).grid(
            row=0, column=1, sticky="w", padx=6, pady=4)

        Label(adv, text="Text Source:").grid(row=0, column=2, sticky="w",
                                             padx=(20, 0), pady=4)
        Combobox(adv, textvariable=self.source_var,
                 values=["auto", "native", "ocr"], state="readonly",
                 width=12).grid(row=0, column=3, sticky="w", padx=6, pady=4)

        Label(adv, text="DPI:").grid(row=1, column=0, sticky="w", pady=4)
        Entry(adv, textvariable=self.dpi_var, width=15).grid(
            row=1, column=1, sticky="w", padx=6, pady=4)

        Label(adv, text="Min Confidence:").grid(row=1, column=2, sticky="w",
                                                padx=(20, 0), pady=4)
        Entry(adv, textvariable=self.conf_var, width=12).grid(
            row=1, column=3, sticky="w", padx=6, pady=4)

        Label(adv, text="Pages:").grid(row=2, column=0, sticky="w", pady=4)
        Entry(adv, textvariable=self.pages_var, width=25).grid(
            row=2, column=1, sticky="w", padx=6, pady=4)

        Label(adv, text="OCR Report:").grid(row=2, column=2, sticky="w",
                                            padx=(20, 0), pady=4)
        Combobox(adv, textvariable=self.ocr_report_var,
                 values=["auto", "full", "off"], state="readonly",
                 width=12).grid(row=2, column=3, sticky="w", padx=6, pady=4)

        Label(adv, text="OCR Workers:").grid(row=3, column=0, sticky="w", pady=4)
        Entry(adv, textvariable=self.workers_var, width=15).grid(
            row=3, column=1, sticky="w", padx=6, pady=4)

        Checkbutton(adv, text="Auto-correct unknown words (Risky)",
                    variable=self.auto_correct_var).grid(
            row=3, column=2, columnspan=2, sticky="w", padx=(20, 0), pady=4)

        Label(adv, text="(blank = all; e.g. 20-40 or 5,10,15)",
              foreground="gray").grid(row=4, column=0, columnspan=2,
                                      sticky="w", padx=6)

        Checkbutton(adv, text="Disable Spellcheck",
                    variable=self.disable_spell_var).grid(
            row=4, column=2, columnspan=2, sticky="w", padx=(20, 0), pady=4)

        action = Frame(main)
        action.pack(fill="x", pady=10)
        self.convert_button = Button(action, text="Start Conversion",
                                     command=self.start_conversion)
        self.convert_button.pack(side="left", padx=5)
        self.status = Label(action, text="Ready.", foreground="blue",
                            font=("Segoe UI", 10, "bold"))
        self.status.pack(side="left", padx=15)

        log_frame = LabelFrame(main, text="Live Processing Log", padding=5)
        log_frame.pack(fill="both", expand=True, pady=5)
        self.log_text = ScrolledText(log_frame, height=15, state="disabled",
                                     wrap="word", font=("Consolas", 9))
        self.log_text.pack(fill="both", expand=True)

    def choose_input(self):
        path = filedialog.askopenfilename(
            title="Choose PDF", filetypes=[("PDF files", "*.pdf")])
        if not path:
            return
        self.input_path.set(path)
        if not self.output_path.get():
            self.output_path.set(str(Path(path).with_suffix(".epub")))

    def choose_output(self):
        path = filedialog.asksaveasfilename(
            title="Save EPUB", defaultextension=".epub",
            filetypes=[("EPUB files", "*.epub")])
        if path:
            self.output_path.set(path)

    def start_conversion(self):
        input_pdf = self.input_path.get().strip()
        output_epub = self.output_path.get().strip()
        if not input_pdf:
            messagebox.showerror("Error", "Choose an input PDF file.")
            return
        if not output_epub:
            output_epub = str(Path(input_pdf).with_suffix(".epub"))
            self.output_path.set(output_epub)

        pages_str = self.pages_var.get().strip() or None

        try:
            parse_page_spec(pages_str)
            dpi = int(self.dpi_var.get().strip())
            min_conf = float(self.conf_var.get().strip())
            workers = int(self.workers_var.get().strip())
            if dpi < 72 or dpi > 1200:
                raise ValueError("DPI must be between 72 and 1200.")
            if min_conf < 0 or min_conf > 100:
                raise ValueError("Confidence must be between 0 and 100.")
            if workers < 1 or workers > 16:
                raise ValueError("OCR Workers must be between 1 and 16.")
        except ValueError as ve:
            messagebox.showerror("Invalid Setting", str(ve))
            return

        self.convert_button.state(["disabled"])
        self.status.config(text="Converting... (Please wait)",
                           foreground="orange")
        self.log_text.configure(state="normal")
        self.log_text.delete(1.0, "end")
        self.log_text.configure(state="disabled")

        threading.Thread(
            target=self.convert_thread,
            args=(input_pdf, output_epub, pages_str, dpi, min_conf, workers),
            daemon=True).start()

    def convert_thread(self, input_pdf, output_epub, pages_str, dpi,
                       min_conf, workers):
        try:
            result = convert_pdf_to_epub(
                input_pdf=Path(input_pdf),
                output_epub=Path(output_epub),
                lang=self.lang.get().strip() or config.DEFAULT_LANGUAGE,
                dpi=dpi,
                min_confidence=min_conf,
                pages=pages_str,
                source=self.source_var.get(),
                spellcheck_enabled=not self.disable_spell_var.get(),
                spellcheck_lang=None,
                auto_correct=self.auto_correct_var.get(),
                ocr_report=self.ocr_report_var.get(),
                ocr_workers=workers,
            )
            self.root.after(0, self.on_success, result)
        except Exception as error:
            traceback.print_exc()
            self.root.after(0, self.on_error, str(error))

    def on_success(self, result):
        self.convert_button.state(["!disabled"])
        self.status.config(text="Finished Successfully!", foreground="green")
        message = f"Conversion finished.\n\nEPUB:\n{result['epub']}\n"
        if result["report"]:
            message += (f"\nReport:\n{result['report']}\n"
                        f"\nLow-confidence CSV:\n{result['csv']}\n")
        messagebox.showinfo("Success", message)

    def on_error(self, error_message):
        self.convert_button.state(["!disabled"])
        self.status.config(text="Error occurred.", foreground="red")
        messagebox.showerror("Conversion Error", error_message)


def main():
    root = Tk()
    app = App(root)
    sys.stdout = TextRedirector(app.log_text)
    sys.stderr = TextRedirector(app.log_text)
    root.mainloop()


if __name__ == "__main__":
    main()