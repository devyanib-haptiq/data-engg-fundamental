"""
Sales Analytics Report Generator

Reads sales_data.csv, cleans it, calculates summary metrics,
prints a report to the terminal, and saves revenue-by-category
to sales_summary.csv.
"""

import pandas as pd

INPUT_FILE = "sales_data.csv"
OUTPUT_FILE = "sales_summary.csv"


def load_data(filepath):
    return pd.read_csv(filepath)


def clean_data(df):
    df = df.drop_duplicates(subset="Order ID")

    required_columns = ["Order ID", "Product", "Quantity", "Unit Price"]
    df = df.dropna(subset=required_columns)

    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
    df["Unit Price"] = pd.to_numeric(df["Unit Price"], errors="coerce")
    df = df.dropna(subset=["Quantity", "Unit Price"])

    df = df[(df["Quantity"] > 0) & (df["Unit Price"] > 0)]

    text_columns = ["Customer Name", "Product", "Category", "City"]
    for column in text_columns:
        df[column] = df[column].astype(str).str.strip()

    df["Category"] = df["Category"].str.title()

    return df


def calculate_metrics(df):
    df["Revenue"] = df["Quantity"] * df["Unit Price"]

    total_orders = df["Order ID"].nunique()
    total_revenue = df["Revenue"].sum()
    average_order_value = total_revenue / total_orders if total_orders else 0

    quantity_by_product = df.groupby("Product")["Quantity"].sum()
    top_selling_product = quantity_by_product.idxmax()

    revenue_by_category = df.groupby("Category")["Revenue"].sum().sort_values(ascending=False)

    revenue_by_customer = df.groupby("Customer Name")["Revenue"].sum().sort_values(ascending=False)
    top_5_customers = revenue_by_customer.head(5)

    revenue_by_city = df.groupby("City")["Revenue"].sum().sort_values(ascending=False)
    top_city = revenue_by_city.idxmax()
    top_city_revenue = revenue_by_city.max()

    return {
        "total_orders": total_orders,
        "total_revenue": total_revenue,
        "average_order_value": average_order_value,
        "top_selling_product": top_selling_product,
        "revenue_by_category": revenue_by_category,
        "top_5_customers": top_5_customers,
        "top_city": top_city,
        "top_city_revenue": top_city_revenue,
    }


def print_report(metrics):
    separator = "=" * 50

    print(separator)
    print("SALES ANALYTICS REPORT")
    print(separator)

    print(f"Total Orders:        {metrics['total_orders']}")
    print(f"Total Revenue:       ${metrics['total_revenue']:,.2f}")
    print(f"Average Order Value: ${metrics['average_order_value']:,.2f}")
    print(f"Top Selling Product: {metrics['top_selling_product']}")

    print(separator)
    print("Revenue by Category")
    print(separator)
    for category, revenue in metrics["revenue_by_category"].items():
        print(f"{category:<20} ${revenue:,.2f}")

    print(separator)
    print("Top 5 Customers by Revenue")
    print(separator)
    for customer, revenue in metrics["top_5_customers"].items():
        print(f"{customer:<20} ${revenue:,.2f}")

    print(separator)
    print("Top City by Revenue")
    print(separator)
    print(f"{metrics['top_city']:<20} ${metrics['top_city_revenue']:,.2f}")
    print(separator)


def save_summary_csv(revenue_by_category, output_path):
    summary = revenue_by_category.round(2).reset_index(name="Revenue")
    summary.to_csv(output_path, index=False)


def main():
    df = load_data(INPUT_FILE)
    df = clean_data(df)
    metrics = calculate_metrics(df)
    print_report(metrics)
    save_summary_csv(metrics["revenue_by_category"], OUTPUT_FILE)
    print(f"\nSaved category revenue summary to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
