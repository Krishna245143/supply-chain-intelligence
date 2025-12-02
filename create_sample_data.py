import pandas as pd
import os

os.makedirs("data/processed", exist_ok=True)

inventory = pd.DataFrame({
    "product_id": [1],
    "product_name": ["Product A"],
    "quantity": [100],
    "warehouse": ["WH1"],
    "unit_cost": [50]
})
inventory.to_parquet("data/processed/inventory")

orders = pd.DataFrame({
    "product_id": [1],
    "quantity": [5],
    "timestamp": ["2024-01-01"]
})
orders.to_parquet("data/processed/orders")

vendors = pd.DataFrame({
    "vendor_id": [1],
    "vendor_name": ["Vendor A"],
    "vendor_rating": [4.5],
    "on_time_delivery_rate": [0.9],
    "defect_rate": [0.05],
    "avg_lead_time_days": [7],
    "cost_variance": [0.0],
    "timestamp": ["2024-01-01"]
})
vendors.to_parquet("data/processed/vendors")

print("OK — sample data created")
