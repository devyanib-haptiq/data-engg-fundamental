# Sales Analytics Report Generator

Reads `sales_data.csv`, cleans the data, calculates sales metrics, prints a
report to the terminal, and saves revenue by category to `sales_summary.csv`.

## Setup

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
```

## Run

```bash
python app.py
```

## Output

- Terminal report: total orders, total revenue, average order value, top
  selling product, revenue by category, top 5 customers, top city by revenue.
- `sales_summary.csv`: revenue by category.
