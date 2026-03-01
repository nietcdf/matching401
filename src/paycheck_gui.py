from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date, datetime, timedelta


DATE_FMT = "%Y-%m-%d"


def parse_date(value: str) -> date:
    """Parse a date in YYYY-MM-DD format."""
    return datetime.strptime(value.strip(), DATE_FMT).date()


def count_biweekly_paychecks_between(start_date: date, paycheck_anchor: date) -> int:
    """
    Count the number of biweekly paychecks from start_date through Dec 31
    of the same year, inclusive.

    Args:
        start_date: The date from which to start counting.
        paycheck_anchor: A known paycheck date on the biweekly schedule.

    Returns:
        Number of paychecks occurring on or after start_date and on or before Dec 31.
    """
    end_of_year = date(start_date.year, 12, 31)

    # Find the first paycheck on or after start_date, based on the anchor schedule.
    days_diff = (start_date - paycheck_anchor).days

    if days_diff <= 0:
        # Anchor is on or after start_date. Move it backward/forward to the proper cycle year if needed.
        first_paycheck = paycheck_anchor
        while first_paycheck - timedelta(days=14) >= start_date:
            first_paycheck -= timedelta(days=14)
    else:
        remainder = days_diff % 14
        days_to_add = 0 if remainder == 0 else 14 - remainder
        first_paycheck = start_date + timedelta(days=days_to_add)

    if first_paycheck > end_of_year:
        return 0

    count = 0
    current = first_paycheck
    while current <= end_of_year:
        count += 1
        current += timedelta(days=14)

    return count


def list_biweekly_paychecks_between(start_date: date, paycheck_anchor: date) -> list[date]:
    """Return the list of paycheck dates from start_date through Dec 31."""
    end_of_year = date(start_date.year, 12, 31)

    days_diff = (start_date - paycheck_anchor).days

    if days_diff <= 0:
        first_paycheck = paycheck_anchor
        while first_paycheck - timedelta(days=14) >= start_date:
            first_paycheck -= timedelta(days=14)
    else:
        remainder = days_diff % 14
        days_to_add = 0 if remainder == 0 else 14 - remainder
        first_paycheck = start_date + timedelta(days=days_to_add)

    paydays: list[date] = []
    current = first_paycheck
    while current <= end_of_year:
        paydays.append(current)
        current += timedelta(days=14)

    return paydays


class PaycheckApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Biweekly Paycheck Counter")
        self.root.geometry("560x420")
        self.root.resizable(False, False)

        self.start_date_var = tk.StringVar()
        self.anchor_date_var = tk.StringVar()
        self.result_var = tk.StringVar(value="Enter dates and click Calculate.")

        self._build_ui()

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=16)
        main.pack(fill="both", expand=True)

        title = ttk.Label(
            main,
            text="Biweekly Paycheck Counter",
            font=("Arial", 16, "bold"),
        )
        title.pack(anchor="w", pady=(0, 12))

        instructions = ttk.Label(
            main,
            text=(
                "Enter:\n"
                "• Start date: the date from which to begin counting\n"
                "• Paycheck anchor date: any known payday on the 14-day cycle\n\n"
                "Use format: YYYY-MM-DD"
            ),
            justify="left",
        )
        instructions.pack(anchor="w", pady=(0, 16))

        form = ttk.Frame(main)
        form.pack(fill="x", pady=(0, 12))

        ttk.Label(form, text="Start date:").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=6)
        start_entry = ttk.Entry(form, textvariable=self.start_date_var, width=20)
        start_entry.grid(row=0, column=1, sticky="w", pady=6)

        ttk.Label(form, text="Paycheck anchor date:").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=6)
        anchor_entry = ttk.Entry(form, textvariable=self.anchor_date_var, width=20)
        anchor_entry.grid(row=1, column=1, sticky="w", pady=6)

        button_row = ttk.Frame(main)
        button_row.pack(fill="x", pady=(4, 12))

        ttk.Button(button_row, text="Calculate", command=self.calculate).pack(side="left")
        ttk.Button(button_row, text="Clear", command=self.clear).pack(side="left", padx=(8, 0))

        result_label = ttk.Label(
            main,
            textvariable=self.result_var,
            font=("Arial", 11, "bold"),
            foreground="blue",
        )
        result_label.pack(anchor="w", pady=(0, 12))

        ttk.Label(main, text="Paycheck dates through end of year:").pack(anchor="w")

        self.output_text = tk.Text(main, height=12, width=64, wrap="none")
        self.output_text.pack(fill="both", expand=True, pady=(6, 0))
        self.output_text.configure(state="disabled")

        start_entry.focus()

    def clear(self) -> None:
        self.start_date_var.set("")
        self.anchor_date_var.set("")
        self.result_var.set("Enter dates and click Calculate.")
        self._set_output("")

    def calculate(self) -> None:
        try:
            start_date = parse_date(self.start_date_var.get())
            anchor_date = parse_date(self.anchor_date_var.get())

            count = count_biweekly_paychecks_between(start_date, anchor_date)
            paydays = list_biweekly_paychecks_between(start_date, anchor_date)

            self.result_var.set(
                f"Number of paychecks from {start_date} through {date(start_date.year, 12, 31)}: {count}"
            )

            if paydays:
                lines = [d.strftime(DATE_FMT) for d in paydays]
                self._set_output("\n".join(lines))
            else:
                self._set_output("No paychecks remain in this year from the given start date.")

        except ValueError:
            messagebox.showerror(
                "Invalid date",
                "Please enter both dates in YYYY-MM-DD format."
            )
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _set_output(self, text: str) -> None:
        self.output_text.configure(state="normal")
        self.output_text.delete("1.0", tk.END)
        self.output_text.insert("1.0", text)
        self.output_text.configure(state="disabled")


def main() -> None:
    root = tk.Tk()
    app = PaycheckApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()