
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

# =====================================================
# 1. INPUT AND OUTPUT PATHS - CHANGE THESE
# =====================================================

INPUT_FILE = r"D:\Prakash\paulfield_yieldmap\Yield_Datanozero.csv"
OUTPUT_FOLDER = r"D:\Prakash\paulfield_yieldmap\output\above3000"

# Column L = column index 11
COLUMN_INDEX = 11

START_THRESHOLD = 3000
END_THRESHOLD = 5000

COUNT_INTERVAL = 100
PLOT_INTERVAL = 500

# Change this if your yield unit is different
YIELD_UNIT = "kg/ha"

SHOW_PLOTS = False

# =====================================================
# 2. CREATE OUTPUT FOLDER
# =====================================================

output = Path(OUTPUT_FOLDER)
output.mkdir(parents=True, exist_ok=True)

plot_folder = output / "Scatter_Plots"
plot_folder.mkdir(exist_ok=True)

# =====================================================
# 3. READ INPUT FILE
# =====================================================

print("Reading input file...")

extension = Path(INPUT_FILE).suffix.lower()

if extension == ".csv":
    df = pd.read_csv(INPUT_FILE, low_memory=False)

elif extension in [".xlsx", ".xlsm"]:
    df = pd.read_excel(INPUT_FILE, sheet_name=0)

else:
    raise ValueError("Input must be CSV or XLSX.")

if len(df.columns) <= COLUMN_INDEX:
    raise ValueError("Input file does not contain column L.")

column_name = df.columns[COLUMN_INDEX]

print("Selected column:", column_name)
print("Total records:", len(df))

# Convert column L to numeric
# First row is treated as the header

values = pd.to_numeric(
    df.iloc[:, COLUMN_INDEX],
    errors="coerce"
)

values = values.replace(
    [np.inf, -np.inf],
    np.nan
)

valid = values.dropna()

if valid.empty:
    raise ValueError("Column L has no valid numeric values.")

total = len(valid)

# =====================================================
# 4. DESCRIPTIVE STATISTICS
# =====================================================

mean = valid.mean()
std = valid.std(ddof=1)

cv = (std / mean * 100) if mean != 0 else np.nan

statistics = pd.DataFrame({
    "Statistic": [
        "Total records",
        "Valid numeric records",
        "Missing or invalid records",
        "Zero values",
        "Negative values",
        "Minimum",
        "Maximum",
        "Range",
        "Mean",
        "Median",
        "Standard deviation",
        "Variance",
        "Coefficient of variation (%)",
        "First quartile (Q1)",
        "Third quartile (Q3)",
        "Interquartile range",
        "5th percentile",
        "95th percentile",
        "Sum"
    ],

    "Value": [
        len(df),
        total,
        len(df) - total,
        (valid == 0).sum(),
        (valid < 0).sum(),
        valid.min(),
        valid.max(),
        valid.max() - valid.min(),
        mean,
        valid.median(),
        std,
        valid.var(ddof=1),
        cv,
        valid.quantile(0.25),
        valid.quantile(0.75),
        valid.quantile(0.75) - valid.quantile(0.25),
        valid.quantile(0.05),
        valid.quantile(0.95),
        valid.sum()
    ]
})

# =====================================================
# 5. COUNTS AT EVERY 100-UNIT THRESHOLD
# =====================================================

results = []

for threshold in range(
    START_THRESHOLD,
    END_THRESHOLD + 1,
    COUNT_INTERVAL
):

    above = int((valid > threshold).sum())

    below_equal = int((valid <= threshold).sum())

    percentage = above / total * 100

    if threshold < END_THRESHOLD:

        upper = threshold + COUNT_INTERVAL

        range_count = int(
            (
                (valid > threshold) &
                (valid <= upper)
            ).sum()
        )

        range_label = f"{threshold} - {upper}"

        range_percentage = range_count / total * 100

    else:

        range_count = None
        range_label = ""
        range_percentage = None

    results.append({
        "Threshold": threshold,
        "Count Above Threshold": above,
        "Count At or Below Threshold": below_equal,
        "Percentage Above (%)": percentage,
        "Yield Range": range_label,
        "Count Within Range": range_count,
        "Percentage Within Range (%)": range_percentage
    })

threshold_table = pd.DataFrame(results)

# =====================================================
# 6. COUNTS AT EVERY 500-UNIT RANGE
# =====================================================

range_results = []

# Values at or below 3500

count = int((valid <= START_THRESHOLD).sum())

range_results.append({
    "Yield Range": f"At or below {START_THRESHOLD}",
    "Count": count,
    "Percentage (%)": count / total * 100
})

# Intermediate ranges

for lower in range(
    START_THRESHOLD,
    END_THRESHOLD,
    PLOT_INTERVAL
):

    upper = lower + PLOT_INTERVAL

    count = int(
        (
            (valid > lower) &
            (valid <= upper)
        ).sum()
    )

    range_results.append({
        "Yield Range": f"{lower} - {upper}",
        "Count": count,
        "Percentage (%)": count / total * 100
    })

# Values above 5000

count = int((valid > END_THRESHOLD).sum())

range_results.append({
    "Yield Range": f"Above {END_THRESHOLD}",
    "Count": count,
    "Percentage (%)": count / total * 100
})

range_table = pd.DataFrame(range_results)

# =====================================================
# 7. EXPORT EXCEL WORKBOOK
# =====================================================

excel_path = output / "Yield_Analysis.xlsx"

with pd.ExcelWriter(
    excel_path,
    engine="openpyxl"
) as writer:

    # Sheet 1: original data

    df.to_excel(
        writer,
        sheet_name="Original_Data",
        index=False
    )

    # Sheet 2: statistical analysis

    statistics.to_excel(
        writer,
        sheet_name="Yield_Analysis",
        startrow=1,
        index=False
    )

    threshold_start = len(statistics) + 5

    threshold_table.to_excel(
        writer,
        sheet_name="Yield_Analysis",
        startrow=threshold_start,
        index=False
    )

    range_start = (
        threshold_start +
        len(threshold_table) + 5
    )

    range_table.to_excel(
        writer,
        sheet_name="Yield_Analysis",
        startrow=range_start,
        index=False
    )

    ws = writer.sheets["Yield_Analysis"]

    ws.cell(1, 1, "DESCRIPTIVE STATISTICS")

    ws.cell(
        threshold_start,
        1,
        "THRESHOLD ANALYSIS - EVERY 100 UNITS"
    )

    ws.cell(
        range_start,
        1,
        "YIELD RANGE ANALYSIS - EVERY 500 UNITS"
    )

    # Format headers

    header_rows = [
        1,
        2,
        threshold_start,
        threshold_start + 1,
        range_start,
        range_start + 1
    ]

    for row_number in header_rows:

        for cell in ws[row_number]:

            if cell.value is not None:

                cell.font = Font(
                    bold=True,
                    color="FFFFFF"
                )

                cell.fill = PatternFill(
                    "solid",
                    fgColor="24536B"
                )

                cell.alignment = Alignment(
                    vertical="center",
                    wrap_text=True
                )

    # Format numerical results

    for row in ws.iter_rows():

        for cell in row:

            if isinstance(cell.value, float):
                cell.number_format = "#,##0.00"

    # Adjust column widths

    for col in ws.columns:

        length = max(
            len(str(cell.value or ""))
            for cell in col
        )

        letter = get_column_letter(col[0].column)

        ws.column_dimensions[letter].width = min(
            max(length + 3, 15),
            48
        )

    ws.freeze_panes = "A3"

    original_ws = writer.sheets["Original_Data"]
    original_ws.freeze_panes = "A2"

    original_ws.auto_filter.ref = original_ws.dimensions

print("Excel workbook created.")

# =====================================================
# 8. SCATTER PLOT - ALL OBSERVATIONS
# =====================================================

# Original Excel row numbers, starting from row 2

x = valid.index.to_numpy() + 2
y = valid.to_numpy()

plt.figure(figsize=(14, 6))

plt.scatter(
    x,
    y,
    s=4,
    alpha=0.5,
    color="steelblue"
)

plt.axhline(
    mean,
    color="red",
    linestyle="--",
    label=f"Mean = {mean:.2f}"
)

plt.xlabel("Original row number")
plt.ylabel(f"Yield ({YIELD_UNIT})")
plt.title("Scatter Plot - All Yield Observations")
plt.legend()
plt.grid(alpha=0.2)
plt.tight_layout()

plt.savefig(
    plot_folder / "01_All_Yield_Observations.png",
    dpi=300
)

if SHOW_PLOTS:
    plt.show()

plt.close()

# =====================================================
# 9. SCATTER PLOTS - EVERY 500 UNITS
# =====================================================

for threshold in range(
    START_THRESHOLD,
    END_THRESHOLD + 1,
    PLOT_INTERVAL
):

    above = y > threshold
    below = y <= threshold

    count = int(above.sum())
    percentage = count / total * 100

    plt.figure(figsize=(14, 6))

    # Values below or equal to threshold

    plt.scatter(
        x[below],
        y[below],
        s=4,
        color="steelblue",
        alpha=0.35,
        label=f"At or below {threshold}"
    )

    # Values above threshold

    plt.scatter(
        x[above],
        y[above],
        s=7,
        color="red",
        alpha=0.7,
        label=f"Above {threshold}: {count:,}"
    )

    plt.axhline(
        threshold,
        color="black",
        linestyle="--",
        linewidth=1.5,
        label=f"Threshold = {threshold}"
    )

    plt.xlabel("Original row number")
    plt.ylabel(f"Yield ({YIELD_UNIT})")

    plt.title(
        f"Yield Above {threshold} {YIELD_UNIT}\n"
        f"Count: {count:,} | Percentage: {percentage:.2f}%"
    )

    plt.legend()
    plt.grid(alpha=0.2)
    plt.tight_layout()

    plt.savefig(
        plot_folder / f"Yield_Above_{threshold}.png",
        dpi=300
    )

    if SHOW_PLOTS:
        plt.show()

    plt.close()

    print(f"Scatter plot above {threshold} completed.")

# =====================================================
# 10. YIELD DISTRIBUTION HISTOGRAM
# =====================================================

plt.figure(figsize=(12, 6))

plt.hist(
    valid,
    bins=60,
    color="steelblue",
    edgecolor="white"
)

for threshold in range(
    START_THRESHOLD,
    END_THRESHOLD + 1,
    PLOT_INTERVAL
):

    plt.axvline(
        threshold,
        linestyle="--",
        label=str(threshold)
    )

plt.xlabel(f"Yield ({YIELD_UNIT})")
plt.ylabel("Number of observations")
plt.title("Yield Distribution and Thresholds")
plt.legend()
plt.grid(alpha=0.2)
plt.tight_layout()

plt.savefig(
    plot_folder / "Yield_Distribution_Histogram.png",
    dpi=300
)

if SHOW_PLOTS:
    plt.show()

plt.close()

# =====================================================
# 11. THRESHOLD COUNT GRAPH
# =====================================================

plt.figure(figsize=(12, 6))

plt.plot(
    threshold_table["Threshold"],
    threshold_table["Count Above Threshold"],
    marker="o",
    linewidth=2
)

plt.xticks(
    threshold_table["Threshold"],
    rotation=45
)

plt.xlabel(f"Yield threshold ({YIELD_UNIT})")
plt.ylabel("Number of observations above threshold")
plt.title("Yield Observation Count by Threshold")
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    plot_folder / "Threshold_Count_Comparison.png",
    dpi=300
)

if SHOW_PLOTS:
    plt.show()

plt.close()

# =====================================================
# 12. PRINT FINAL RESULTS
# =====================================================

print("\n" + "=" * 60)
print("YIELD ANALYSIS COMPLETED")
print("=" * 60)

print("\nDESCRIPTIVE STATISTICS:")
print(statistics.round(3).to_string(index=False))

print("\nTHRESHOLD ANALYSIS:")
print(threshold_table.round(3).to_string(index=False))

print("\n500-UNIT RANGE ANALYSIS:")
print(range_table.round(3).to_string(index=False))

print("\nExcel output:")
print(excel_path)

print("\nScatter plots:")
print(plot_folder)

print("\nAll processing completed successfully!")
