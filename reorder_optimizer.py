"""
Reorder Optimization - Calculate optimal reorder quantities and vendors
"""
import pandas as pd
import numpy as np
from scipy import stats
from pulp import *
import yaml

# Load config
with open('config/config.yaml', 'r') as f:
    config = yaml.safe_load(f)

class ReorderOptimizer:
    def __init__(self):
        self.service_level = config['optimization']['reorder_point_service_level']
        self.lead_time_buffer = config['optimization']['lead_time_buffer_days']
        self.min_order_qty = config['optimization']['min_order_quantity']
    
    def calculate_economic_order_quantity(self, annual_demand, order_cost, holding_cost_rate, unit_cost):
        """Calculate EOQ (Economic Order Quantity)"""
        if annual_demand <= 0 or unit_cost <= 0:
            return self.min_order_qty
        
        holding_cost = holding_cost_rate * unit_cost
        
        if holding_cost <= 0:
            return self.min_order_qty
        
        eoq = np.sqrt((2 * annual_demand * order_cost) / holding_cost)
        return max(self.min_order_qty, int(eoq))
    
    def calculate_reorder_point(self, daily_demand, lead_time_days, demand_std):
        """Calculate reorder point with safety stock"""
        # Average demand during lead time
        lead_time_demand = daily_demand * lead_time_days
        
        # Safety stock calculation
        z_score = stats.norm.ppf(self.service_level)
        safety_stock = z_score * demand_std * np.sqrt(lead_time_days)
        
        reorder_point = lead_time_demand + safety_stock
        return max(self.min_order_qty, int(reorder_point))
    
    def optimize_reorder_for_product(self, product_id, inventory_df, orders_df, vendors_df):
        """Generate optimal reorder recommendation for a product"""
        # Get current inventory
        try:
            current_inv = inventory_df[inventory_df['product_id'] == product_id].iloc[-1]
        except:
            return None
        
        # Calculate demand statistics
        product_orders = orders_df[orders_df['product_id'] == product_id]
        
        if len(product_orders) < 7:
            return None
        
        product_orders['timestamp'] = pd.to_datetime(product_orders['timestamp'])
        daily_demand = product_orders.groupby(product_orders['timestamp'].dt.date)['quantity'].sum()
        
        avg_daily_demand = daily_demand.mean()
        demand_std = daily_demand.std()
        annual_demand = avg_daily_demand * 365
        
        # Get best vendor
        best_vendor = self.select_best_vendor(product_id, vendors_df)
        
        if best_vendor is None:
            lead_time = 7
            unit_cost = current_inv.get('unit_cost', 100)
        else:
            lead_time = best_vendor['avg_lead_time_days']
            unit_cost = current_inv.get('unit_cost', 100) * (1 + best_vendor.get('cost_variance', 0))
        
        # Calculate optimal quantities
        order_cost = 500  # Assumed order processing cost
        holding_cost_rate = 0.25  # 25% annual holding cost
        
        eoq = self.calculate_economic_order_quantity(
            annual_demand, order_cost, holding_cost_rate, unit_cost
        )
        
        reorder_point = self.calculate_reorder_point(
            avg_daily_demand, lead_time + self.lead_time_buffer, demand_std
        )
        
        # Determine if reorder is needed
        current_quantity = current_inv['quantity']
        should_reorder = current_quantity <= reorder_point
        
        if should_reorder:
            # Calculate order quantity (round up to EOQ or multiples)
            shortage = reorder_point - current_quantity
            order_quantity = max(eoq, shortage)
            
            # Round to nearest multiple of min_order_qty
            order_quantity = int(np.ceil(order_quantity / self.min_order_qty) * self.min_order_qty)
        else:
            order_quantity = 0
        
        # Calculate financial impact
        order_cost_total = order_cost if should_reorder else 0
        inventory_cost = order_quantity * unit_cost if should_reorder else 0
        annual_holding_cost = (order_quantity / 2) * holding_cost_rate * unit_cost
        
        potential_savings = self._calculate_savings(
            current_quantity, reorder_point, avg_daily_demand, unit_cost * 1.5  # Assume 50% premium for stockout
        )
        
        return {
            'product_id': product_id,
            'product_name': current_inv['product_name'],
            'warehouse': current_inv['warehouse'],
            'current_quantity': int(current_quantity),
            'reorder_point': int(reorder_point),
            'economic_order_quantity': int(eoq),
            'recommended_order_quantity': int(order_quantity),
            'should_reorder': should_reorder,
            'best_vendor': best_vendor,
            'avg_daily_demand': round(avg_daily_demand, 2),
            'lead_time_days': lead_time,
            'unit_cost': round(unit_cost, 2),
            'total_order_cost': round(order_cost_total + inventory_cost, 2),
            'estimated_annual_holding_cost': round(annual_holding_cost, 2),
            'potential_savings': round(potential_savings, 2),
            'urgency': self._calculate_urgency(current_quantity, reorder_point, avg_daily_demand)
        }
    
    def select_best_vendor(self, product_id, vendors_df):
        """Select best vendor based on performance metrics"""
        if len(vendors_df) == 0:
            return None
        
        # Get latest vendor data
        latest_vendors = vendors_df.sort_values('timestamp').groupby('vendor_id').last()
        
        # Score vendors
        latest_vendors['score'] = (
            latest_vendors['vendor_rating'] * 0.4 +
            latest_vendors['on_time_delivery_rate'] * 5 * 0.3 +
            (1 - latest_vendors['defect_rate']) * 5 * 0.2 +
            (1 - abs(latest_vendors['cost_variance'])) * 5 * 0.1
        )
        
        # Get top vendor
        best_vendor = latest_vendors.nlargest(1, 'score').iloc[0]
        
        return {
            'vendor_id': best_vendor.name,
            'vendor_name': best_vendor['vendor_name'],
            'vendor_rating': round(best_vendor['vendor_rating'], 2),
            'on_time_delivery_rate': round(best_vendor['on_time_delivery_rate'], 2),
            'avg_lead_time_days': int(best_vendor['avg_lead_time_days']),
            'defect_rate': round(best_vendor['defect_rate'], 3),
            'cost_variance': round(best_vendor['cost_variance'], 3),
            'score': round(best_vendor['score'], 2)
        }
    
    def _calculate_savings(self, current_qty, reorder_point, daily_demand, stockout_cost):
        """Calculate potential savings from avoiding stockout"""
        if current_qty >= reorder_point:
            return 0
        
        days_until_stockout = current_qty / daily_demand if daily_demand > 0 else 0
        
        if days_until_stockout < 3:
            # High risk of stockout - calculate lost sales
            potential_lost_demand = daily_demand * 7  # Assume 1 week impact
            savings = potential_lost_demand * stockout_cost
            return savings
        
        return 0
    
    def _calculate_urgency(self, current_qty, reorder_point, daily_demand):
        """Calculate urgency level"""
        if current_qty == 0:
            return 'CRITICAL'
        
        days_remaining = current_qty / daily_demand if daily_demand > 0 else 999
        
        if days_remaining < 2:
            return 'CRITICAL'
        elif days_remaining < 5:
            return 'HIGH'
        elif current_qty <= reorder_point:
            return 'MEDIUM'
        else:
            return 'LOW'
    
    def optimize_multi_product_order(self, recommendations, budget_constraint=None):
        """Optimize order across multiple products with budget constraint"""
        if not recommendations:
            return []
        
        # Filter products that need reorder
        needs_reorder = [r for r in recommendations if r['should_reorder']]
        
        if not needs_reorder:
            return []
        
        if budget_constraint is None:
            return needs_reorder
        
        # LP optimization to maximize savings within budget
        prob = LpProblem("Reorder_Optimization", LpMaximize)
        
        # Decision variables
        order_vars = {r['product_id']: LpVariable(f"order_{r['product_id']}", 
                                                   lowBound=0, 
                                                   upBound=1, 
                                                   cat='Binary')
                      for r in needs_reorder}
        
        # Objective: maximize savings
        prob += lpSum([r['potential_savings'] * order_vars[r['product_id']] 
                       for r in needs_reorder])
        
        # Constraint: budget
        prob += lpSum([r['total_order_cost'] * order_vars[r['product_id']] 
                       for r in needs_reorder]) <= budget_constraint
        
        # Solve
        prob.solve(PULP_CBC_CMD(msg=0))
        
        # Extract solution
        optimized = []
        for r in needs_reorder:
            if order_vars[r['product_id']].varValue == 1:
                optimized.append(r)
        
        return optimized

def generate_reorder_recommendations(data_path, budget_constraint=None):
    """Generate reorder recommendations for all products"""
    print("🎯 Generating reorder optimization recommendations...")
    
    try:
        inventory_df = pd.read_parquet(f"{data_path}/inventory")
        orders_df = pd.read_parquet(f"{data_path}/orders")
        vendors_df = pd.read_parquet(f"{data_path}/vendors")
    except Exception as e:
        print(f"⚠️  Data not available: {e}")
        return []
    
    optimizer = ReorderOptimizer()
    recommendations = []
    
    # Generate recommendations for each product
    for product_id in inventory_df['product_id'].unique():
        rec = optimizer.optimize_reorder_for_product(
            product_id, inventory_df, orders_df, vendors_df
        )
        if rec:
            recommendations.append(rec)
    
    # Optimize across products if budget constraint exists
    if budget_constraint:
        recommendations = optimizer.optimize_multi_product_order(
            recommendations, budget_constraint
        )
    
    # Sort by urgency and savings
    urgency_order = {'CRITICAL': 0, 'HIGH': 1, 'MEDIUM': 2, 'LOW': 3}
    recommendations.sort(
        key=lambda x: (urgency_order[x['urgency']], -x['potential_savings'])
    )
    
    print(f"✅ Generated {len(recommendations)} reorder recommendations")
    return recommendations

if __name__ == '__main__':
    recs = generate_reorder_recommendations(config['database']['path'])
    print(f"\n📦 Top 5 Reorder Recommendations:\n")
    for i, rec in enumerate(recs[:5], 1):
        print(f"{i}. [{rec['urgency']}] {rec['product_name']} at {rec['warehouse']}")
        print(f"   Order Qty: {rec['recommended_order_quantity']} | "
              f"Cost: ₹{rec['total_order_cost']:,.0f} | "
              f"Savings: ₹{rec['potential_savings']:,.0f}")
        if rec['best_vendor']:
            print(f"   Vendor: {rec['best_vendor']['vendor_name']} "
                  f"(Rating: {rec['best_vendor']['vendor_rating']})\n")
