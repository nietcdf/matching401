from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox
from dataclasses import dataclass

# -------------------------------------------------------------
# SEX-SPECIFIC LIFE EXPECTANCY TABLES (Simplified SSA Period Data)
# Remaining life expectancy in YEARS at given age
# -------------------------------------------------------------

LIFE_EXPECTANCY_MALE = {
    50: 29.7, 51: 28.9, 52: 28.1, 53: 27.3, 54: 26.5,
    55: 25.7, 56: 24.9, 57: 24.1, 58: 23.3, 59: 22.6,
    60: 21.8, 61: 21.1, 62: 20.3, 63: 19.6, 64: 18.8,
    65: 18.2, 66: 17.5, 67: 16.8, 68: 16.1, 69: 15.4,
    70: 14.3, 71: 13.8, 72: 13.3, 73: 12.7, 74: 12.1,
    75: 11.4, 76: 10.8, 77: 10.2, 78:  9.6, 79:  9.0,
    80:  8.6, 81:  8.1, 82:  7.6, 83:  7.2, 84:  6.7,
    85:  6.3, 86:  5.9, 87:  5.5, 88:  5.2, 89:  4.9,
    90:  4.6, 91:  4.3, 92:  4.0, 93:  3.7, 94:  3.4,
    95:  3.2
}

LIFE_EXPECTANCY_FEMALE = {
    50: 33.1, 51: 32.3, 52: 31.5, 53: 30.7, 54: 29.9,
    55: 29.1, 56: 28.3, 57: 27.5, 58: 26.8, 59: 26.0,
    60: 25.3, 61: 24.5, 62: 23.8, 63: 23.0, 64: 22.3,
    65: 21.5, 66: 20.8, 67: 20.1, 68: 19.4, 69: 18.7,
    70: 17.9, 71: 17.3, 72: 16.7, 73: 16.0, 74: 15.4,
    75: 14.8, 76: 14.2, 77: 13.6, 78: 13.0, 79: 12.4,
    80: 11.9, 81: 11.4, 82: 10.9, 83: 10.4, 84:  9.9,
    85:  9.4, 86:  9.0, 87:  8.6, 88:  8.2, 89:  7.8,
    90:  7.4, 91:  7.1, 92:  6.7, 93:  6.4, 94:  6.1,
    95:  5.8
}


def lookup_life_expectancy(age: int, sex: str) -> float:
    """Return life expectancy using sex-specific table."""
    table = LIFE_EXPECTANCY_MALE if sex == "Male" else LIFE_EXPECTANCY_FEMALE
    ages = sorted(table.keys())

    if age <= ages[0]:
        return table[ages[0]]
    if age >= ages[-1]:
        return table[ages[-1]]

    closest = min(ages, key=lambda a: abs(a - age))
    return table[closest]


# -------------------------------------------------------------
# Core pension math (same as earlier version)
# -------------------------------------------------------------

MONTHS_PER_YEAR = 12

@dataclass
class PensionInputs:
    member_only_monthly: float
    joint_monthly: float
    survivor_percent: float
    member_years: float
    spouse_years: float
    annual_discount_rate: float
    annual_cola_rate: float = 0.0
    annual_reduction_rate: float = 0.0


@dataclass
class PensionResult:
    total_nominal_member_only: float
    total_nominal_joint: float
    pv_member_only: float
    pv_joint: float
    survivor_monthly_after_death: float
    survivor_years: float
    rec_nominal: str
    rec_pv: str


def monthly_discount_rate(r): return (1+r)**(1/12)-1
def monthly_growth_rate(g): return (1+g)**(1/12)-1


def nominal_adjusted(payment, months, cola, reduction):
    if months <= 0: return 0
    gm = monthly_growth_rate(cola)
    rm = monthly_growth_rate(reduction)

    total = 0
    p = payment

    print(f"Starting nominal calculation: payment={payment}, months={months}, cola={cola:.2%}, reduction={reduction:.2%}")
    for _ in range(months):
        total += p
        p *= (1 + gm)
        p *= (1 - rm)
        print(f"total {total:.2f}, next payment {p:.2f}")
    print(f"Ending nominal calculation: payment={payment}, months={months}, cola={cola:.2%}, reduction={reduction:.2%}")

    return total


def pv_adjusted(payment, months, discount, cola, reduction, defer=0):
    if months <= 0: return 0
    rm = monthly_discount_rate(discount)
    gm = monthly_growth_rate(cola)
    red = monthly_growth_rate(reduction)

    pv = 0
    p = payment

    for i in range(1, months+1):
        pv += p / ((1+rm)**(defer+i))
        p *= (1 + gm)
        p *= (1 - red)

    return pv


def calculate_pension(inputs: PensionInputs) -> PensionResult:
    member_months = round(inputs.member_years * 12)
    spouse_months = round(inputs.spouse_years * 12)
    survivor_months = max(0, spouse_months - member_months)

    survivor_monthly = inputs.joint_monthly * inputs.survivor_percent

    nominal_mo = nominal_adjusted(inputs.member_only_monthly, member_months, inputs.annual_cola_rate, inputs.annual_reduction_rate)
    nominal_joint_member = nominal_adjusted(inputs.joint_monthly, member_months, inputs.annual_cola_rate, inputs.annual_reduction_rate)

    cola_m = monthly_growth_rate(inputs.annual_cola_rate)
    survivor_start = inputs.joint_monthly * ((1+cola_m)**member_months) * inputs.survivor_percent

    nominal_joint_surv = nominal_adjusted(survivor_start, survivor_months, inputs.annual_cola_rate, inputs.annual_reduction_rate)
    nominal_joint = nominal_joint_member + nominal_joint_surv

    pv_mo = pv_adjusted(inputs.member_only_monthly, member_months, 
                        inputs.annual_discount_rate, inputs.annual_cola_rate, inputs.annual_reduction_rate)
    pv_joint_member = pv_adjusted(inputs.joint_monthly, member_months, inputs.annual_discount_rate, 
                                  inputs.annual_cola_rate, inputs.annual_reduction_rate)
    pv_joint_surv = pv_adjusted(survivor_start, survivor_months, inputs.annual_discount_rate, 
                                inputs.annual_cola_rate, inputs.annual_reduction_rate, defer=member_months)
    pv_joint = pv_joint_member + pv_joint_surv

    rec_nominal = "Member-only" if nominal_mo > nominal_joint else "Joint-and-Survivor"
    rec_pv = "Member-only" if pv_mo > pv_joint else "Joint-and-Survivor"

    return PensionResult(nominal_mo, nominal_joint, pv_mo, pv_joint,
                         survivor_monthly, survivor_months/12, rec_nominal, rec_pv)


def parse_rate(s: str) -> float:
    s = s.strip().replace("%","")
    v = float(s)
    if v > 1: v /= 100
    return v


def format_money(x): return f"${x:,.2f}"


# -------------------------------------------------------------
# GUI
# -------------------------------------------------------------

class PensionGUI:
    def __init__(self, root):
        self.root = root
        root.title("Pension Calculator (Sex-Specific Life Tables)")
        root.geometry("900x900")

        self._init_vars()
        self._build()

    def _init_vars(self):
        self.member_only_var = tk.StringVar(value="3200")
        self.joint_var = tk.StringVar(value="2800")
        self.survivor_var = tk.StringVar(value="100%")

        self.member_age_var = tk.StringVar(value="62")
        self.member_sex_var = tk.StringVar(value="Male")

        self.spouse_age_var = tk.StringVar(value="63")
        self.spouse_sex_var = tk.StringVar(value="Female")

        self.discount_var = tk.StringVar(value="3%")
        self.cola_var = tk.StringVar(value="2%")
        self.reduction_var = tk.StringVar(value="0%")   
        

    def _build(self):
        frame = ttk.Frame(self.root, padding=10)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Pension Option Calculator",
                  font=("Arial", 22, "bold")).pack(pady=10)

        form = ttk.Frame(frame)
        form.pack(pady=10)

        # Member & spouse sections
        fields = [
            ("Member-only monthly (n)", self.member_only_var),
            ("Joint monthly (m)", self.joint_var),
            ("Survivor percent", self.survivor_var),
        ]

        r = 0
        for label, var in fields:
            ttk.Label(form, text=label).grid(row=r, column=0, sticky="w", padx=8, pady=4)
            ttk.Entry(form, textvariable=var, width=20).grid(row=r, column=1)
            r += 1

        ttk.Label(form, text="Member age").grid(row=r, column=0, sticky="w", padx=8, pady=4)
        ttk.Entry(form, textvariable=self.member_age_var, width=10).grid(row=r, column=1)
        r += 1

        ttk.Label(form, text="Member sex").grid(row=r, column=0, sticky="w", padx=8, pady=4)
        ttk.OptionMenu(form, self.member_sex_var, "Male", "Male", "Female").grid(row=r, column=1, sticky="w")
        r += 1

        ttk.Label(form, text="Spouse age").grid(row=r, column=0, sticky="w", padx=8, pady=4)
        ttk.Entry(form, textvariable=self.spouse_age_var, width=10).grid(row=r, column=1)
        r += 1

        ttk.Label(form, text="Spouse sex").grid(row=r, column=0, sticky="w", padx=8, pady=4)
        ttk.OptionMenu(form, self.spouse_sex_var, "Female", "Male", "Female").grid(row=r, column=1, sticky="w")
        r += 1

        ttk.Label(form, text="Discount rate").grid(row=r, column=0, sticky="w", padx=8, pady=4)
        ttk.Entry(form, textvariable=self.discount_var, width=10).grid(row=r, column=1)
        r += 1

        ttk.Label(form, text="COLA rate").grid(row=r, column=0, sticky="w", padx=8, pady=4)
        ttk.Entry(form, textvariable=self.cola_var, width=10).grid(row=r, column=1)
        r += 1

        ttk.Label(form, text="Reduction rate").grid(row=r, column=0, sticky="w", padx=8, pady=4)
        ttk.Entry(form, textvariable=self.reduction_var, width=10).grid(row=r, column=1)
        r += 1

        # Buttons
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=8)

        ttk.Button(btn_frame, text="Calculate", command=self.calculate).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Clear", command=self.clear).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Discount Sensitivity",
           command=self.show_sensitivity).pack(side="left", padx=5)


        # Output area
        self.output = tk.Text(frame, width=100, height=35)
        self.output.pack(pady=10)
        self.output.configure(state="disabled")

    def clear(self):
        self.output.configure(state="normal")
        self.output.delete("1.0", tk.END)
        self.output.configure(state="disabled")

    def calculate(self):
        try:
            # Life expectancy lookup
            m_age = int(self.member_age_var.get())
            s_age = int(self.spouse_age_var.get())

            m_exp = lookup_life_expectancy(m_age, self.member_sex_var.get())
            s_exp = lookup_life_expectancy(s_age, self.spouse_sex_var.get())

            inputs = PensionInputs(
                member_only_monthly=float(self.member_only_var.get()),
                joint_monthly=float(self.joint_var.get()),
                survivor_percent=parse_rate(self.survivor_var.get()),
                member_years=m_exp,
                spouse_years=s_exp,
                annual_discount_rate=parse_rate(self.discount_var.get()),
                annual_cola_rate=parse_rate(self.cola_var.get()),
                annual_reduction_rate=parse_rate(self.reduction_var.get()),
            )

            result = calculate_pension(inputs)

            text = []
            text.append("PENSION OPTION ANALYSIS (Sex-Specific Tables)\n")
            text.append(f"Member: age {m_age}, sex {self.member_sex_var.get()}, LE = {m_exp:.2f} years")
            text.append(f"Spouse: age {s_age}, sex {self.spouse_sex_var.get()}, LE = {s_exp:.2f} years\n")

            text.append(f"Member-only monthly (n):      {format_money(inputs.member_only_monthly)}")
            text.append(f"Joint monthly (m):            {format_money(inputs.joint_monthly)}")
            text.append(f"Survivor percent:             {inputs.survivor_percent:.0%}")
            text.append(f"Survivor monthly amount:      {format_money(result.survivor_monthly_after_death)}")
            text.append("")
            text.append(f"Discount rate:                {inputs.annual_discount_rate:.2%}")
            text.append(f"COLA rate:                    {inputs.annual_cola_rate:.2%}")
            text.append("")

            text.append("RESULTS")
            text.append(f"Nominal – Member-only:        {format_money(result.total_nominal_member_only)}")
            text.append(f"Nominal – Joint option:       {format_money(result.total_nominal_joint)}\n")

            text.append(f"PV – Member-only:             {format_money(result.pv_member_only)}")
            text.append(f"PV – Joint option:            {format_money(result.pv_joint)}\n")

            text.append(f"Recommendation (Nominal):     {result.rec_nominal}")
            text.append(f"Recommendation (PresentValue):{result.rec_pv}")

            self.output.configure(state="normal")
            self.output.delete("1.0", tk.END)
            self.output.insert("1.0", "\n".join(text))
            self.output.configure(state="disabled")

        except Exception as e:
            messagebox.showerror("Error", str(e))

    def show_sensitivity(self):
        try:
            # Same parsing logic as in calculate()
            m_age = int(self.member_age_var.get())
            s_age = int(self.spouse_age_var.get())

            m_exp = lookup_life_expectancy(m_age, self.member_sex_var.get())
            s_exp = lookup_life_expectancy(s_age, self.spouse_sex_var.get())

            inputs = PensionInputs(
                member_only_monthly=float(self.member_only_var.get()),
                joint_monthly=float(self.joint_var.get()),
                survivor_percent=parse_rate(self.survivor_var.get()),
                member_years=m_exp,
                spouse_years=s_exp,
                annual_discount_rate=parse_rate(self.discount_var.get()),
                annual_cola_rate=parse_rate(self.cola_var.get()),
            )

            table = generate_discount_sensitivity_table(inputs)

            text = []
            text.append("DISCOUNT RATE SENSITIVITY TABLE")
            text.append("Rate   |   PV Member-Only   |    PV Joint    | Best")
            text.append("-------------------------------------------------------------")

            for r, pv_mo, pv_j, best in table:
                text.append(f"{r:4.1%} | {pv_mo:>14,.0f}     | {pv_j:>14,.0f}    | {best}")

            self.output.configure(state="normal")
            self.output.delete("1.0", tk.END)
            self.output.insert("1.0", "\n".join(text))
            self.output.configure(state="disabled")

        except Exception as e:
            messagebox.showerror("Error", str(e))


def generate_discount_sensitivity_table(inputs: PensionInputs,
                                        min_rate=0.01,
                                        max_rate=0.07,
                                        step=0.01):
    """Run pension comparison across a range of discount rates."""
    rows = []
    r = min_rate
    while r <= max_rate + 1e-9:
        test_inputs = PensionInputs(
            member_only_monthly=inputs.member_only_monthly,
            joint_monthly=inputs.joint_monthly,
            survivor_percent=inputs.survivor_percent,
            member_years=inputs.member_years,
            spouse_years=inputs.spouse_years,
            annual_discount_rate=r,
            annual_cola_rate=inputs.annual_cola_rate,
            annual_reduction_rate=inputs.annual_reduction_rate
        )
        res = calculate_pension(test_inputs)

        best = "Joint" if res.pv_joint > res.pv_member_only else "Member"

        rows.append((r, res.pv_member_only, res.pv_joint, best))
        r += step

    return rows


def main():
    root = tk.Tk()
    PensionGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()