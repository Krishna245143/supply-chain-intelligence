"""
AI Risk Analyzer - Natural language explanations of supply chain risks
"""
import pandas as pd
import yaml
from datetime import datetime, timedelta

# Load config
with open('config/config.yaml', 'r') as f:
    config = yaml.safe_load(f)

class RiskAnalyzer:
    def __init__(self):
        self.risk_thresholds = config['business_rules']
    
    def analyze_all_risks(self, data_path):
        """Analyze all types of supply chain risks"""
        risks = {
            'critical': [],
            'high': [],
            'medium': [],
            'low': []
        }
        
        # Load data
        try:
            inventory_df = pd.read_parquet(f"{data_path}/inventory")
            orders_df = pd.read_parquet(f"{data_path}/orders")
            logistics_df = pd.read_parquet(f"{data_path}/logistics")
            vendors_df = pd.read_parquet(f"{data_path}/vendors")
        except Exception as e:
            print(f"⚠️  Data not available: {e}")
            return risks
        
        # Analyze different risk categories
        stockout_risks = self.analyze_stockout_risk(inventory_df, orders_df)
        delay_risks = self.analyze_delay_risk(logistics_df)
        vendor_risks = self.analyze_vendor_risk(vendors_df)
        overstock_risks = self.analyze_overstock_risk(inventory_df)
        
        # Categorize by severity
        all_risks = stockout_risks + delay_risks + vendor_risks + overstock_risks
        
        for risk in all_risks:
            risks[risk['severity']].append(risk)
        
        return risks
    
    def analyze_stockout_risk(self, inventory_df, orders_df):
        """Identify products at risk of stockout"""
        risks = []
        
        # Get latest inventory
        latest_inventory = inventory_df.sort_values('timestamp').groupby('product_id').last()
        
        # Calculate demand rate
        orders_df['timestamp'] = pd.to_datetime(orders_df['timestamp'])
        recent_orders = orders_df[orders_df['timestamp'] > (pd.Timestamp.now() - pd.Timedelta(days=7))]
        demand_rate = recent_orders.groupby('product_id')['quantity'].sum() / 7
        
        for product_id, inv in latest_inventory.iterrows():
            if product_id not in demand_rate.index:
                continue
            
            daily_demand = demand_rate[product_id]
            days_remaining = inv['quantity'] / daily_demand if daily_demand > 0 else float('inf')
            
            if days_remaining < self.risk_thresholds['stockout_threshold_days']:
                severity = 'critical' if days_remaining < 1 else 'high'
                
                risk = {
                    'type': 'stockout',
                    'severity': severity,
                    'product_id': product_id,
                    'product_name': inv['product_name'],
                    'warehouse': inv['warehouse'],
                    'current_quantity': int(inv['quantity']),
                    'days_until_stockout': round(days_remaining, 1),
                    'daily_demand': round(daily_demand, 1),
                    'explanation': self._generate_stockout_explanation(
                        inv['product_name'], 
                        inv['warehouse'],
                        inv['quantity'],
                        days_remaining,
                        daily_demand
                    )
                }
                risks.append(risk)
        
        return risks
    
    def analyze_delay_risk(self, logistics_df):
        """Identify critical shipment delays"""
        risks = []
        
        delayed_shipments = logistics_df[logistics_df['delay_hours'] > 
                                         self.risk_thresholds['critical_delay_hours']]
        
        for _, shipment in delayed_shipments.iterrows():
            severity = 'critical' if shipment['delay_hours'] > 72 else 'high'
            
            risk = {
                'type': 'delay',
                'severity': severity,
                'shipment_id': shipment['shipment_id'],
                'origin': shipment['origin'],
                'destination': shipment['destination'],
                'delay_hours': int(shipment['delay_hours']),
                'carrier': shipment['carrier'],
                'estimated_cost_impact': float(shipment.get('estimated_cost_impact', 0)),
                'explanation': self._generate_delay_explanation(
                    shipment['shipment_id'],
                    shipment['origin'],
                    shipment['destination'],
                    shipment['delay_hours'],
                    shipment['carrier']
                )
            }
            risks.append(risk)
        
        return risks
    
    def analyze_vendor_risk(self, vendors_df):
        """Identify underperforming vendors"""
        risks = []
        
        # Get latest vendor metrics
        latest_vendors = vendors_df.sort_values('timestamp').groupby('vendor_id').last()
        
        poor_vendors = latest_vendors[
            (latest_vendors['vendor_rating'] < self.risk_thresholds['vendor_rating_min']) |
            (latest_vendors['defect_rate'] > 0.05) |
            (latest_vendors['on_time_delivery_rate'] < 0.85)
        ]
        
        for vendor_id, vendor in poor_vendors.iterrows():
            severity = 'high' if vendor['vendor_rating'] < 3.0 else 'medium'
            
            risk = {
                'type': 'vendor_performance',
                'severity': severity,
                'vendor_id': vendor_id,
                'vendor_name': vendor['vendor_name'],
                'vendor_rating': round(vendor['vendor_rating'], 2),
                'quality_score': round(vendor['quality_score'], 2),
                'on_time_rate': round(vendor['on_time_delivery_rate'], 2),
                'defect_rate': round(vendor['defect_rate'], 3),
                'explanation': self._generate_vendor_explanation(
                    vendor['vendor_name'],
                    vendor['vendor_rating'],
                    vendor['on_time_delivery_rate'],
                    vendor['defect_rate']
                )
            }
            risks.append(risk)
        
        return risks
    
    def analyze_overstock_risk(self, inventory_df):
        """Identify overstock situations"""
        risks = []
        
        latest_inventory = inventory_df.sort_values('timestamp').groupby(['product_id', 'warehouse']).last()
        
        overstocked = latest_inventory[
            latest_inventory['quantity'] > 
            latest_inventory['reorder_point'] * self.risk_thresholds['overstock_threshold_ratio']
        ]
        
        for (product_id, warehouse), inv in overstocked.iterrows():
            excess = inv['quantity'] - inv['reorder_point']
            tied_capital = excess * inv['unit_cost']
            
            risk = {
                'type': 'overstock',
                'severity': 'medium' if tied_capital > 100000 else 'low',
                'product_id': product_id,
                'product_name': inv['product_name'],
                'warehouse': warehouse,
                'quantity': int(inv['quantity']),
                'reorder_point': int(inv['reorder_point']),
                'excess_quantity': int(excess),
                'tied_capital': round(tied_capital, 2),
                'explanation': self._generate_overstock_explanation(
                    inv['product_name'],
                    warehouse,
                    inv['quantity'],
                    excess,
                    tied_capital
                )
            }
            risks.append(risk)
        
        return risks
    
    def _generate_stockout_explanation(self, product, warehouse, quantity, days, demand):
        """Generate natural language explanation for stockout risk"""
        return (f"⚠️ STOCKOUT ALERT: {product} at {warehouse} warehouse is critically low. "
                f"Current stock: {int(quantity)} units. At current demand rate of {demand:.1f} units/day, "
                f"we'll run out in {days:.1f} days. Immediate reorder recommended to avoid "
                f"sales loss and customer dissatisfaction.")
    
    def _generate_delay_explanation(self, shipment_id, origin, destination, hours, carrier):
        """Generate natural language explanation for delays"""
        days = hours / 24
        return (f"🚨 CRITICAL DELAY: Shipment {shipment_id} from {origin} to {destination} "
                f"via {carrier} is delayed by {hours} hours ({days:.1f} days). "
                f"This may impact customer delivery commitments and incur penalty costs. "
                f"Recommend immediate escalation with carrier.")
    
    def _generate_vendor_explanation(self, vendor, rating, on_time, defect):
        """Generate natural language explanation for vendor issues"""
        issues = []
        if rating < 3.0:
            issues.append(f"overall rating is poor ({rating:.1f}/5.0)")
        if on_time < 0.85:
            issues.append(f"on-time delivery rate is only {on_time*100:.0f}%")
        if defect > 0.05:
            issues.append(f"defect rate is high ({defect*100:.1f}%)")
        
        issues_text = ", ".join(issues)
        return (f"⚠️ VENDOR RISK: {vendor} is underperforming - {issues_text}. "
                f"Consider engaging alternative suppliers or renegotiating terms.")
    
    def _generate_overstock_explanation(self, product, warehouse, quantity, excess, capital):
        """Generate natural language explanation for overstock"""
        return (f"💰 OVERSTOCK: {product} at {warehouse} is significantly overstocked. "
                f"Current: {int(quantity)} units, {int(excess)} units above optimal level. "
                f"₹{capital:,.0f} in working capital is tied up. "
                f"Consider promotional campaigns or redistribution to other warehouses.")

def get_top_risks(data_path, limit=10):
    """Get top risks across all categories"""
    analyzer = RiskAnalyzer()
    all_risks = analyzer.analyze_all_risks(data_path)
    
    # Flatten and sort by severity
    severity_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
    risks_list = []
    
    for severity, risks in all_risks.items():
        for risk in risks:
            risks_list.append(risk)
    
    risks_list.sort(key=lambda x: severity_order[x['severity']])
    
    return risks_list[:limit]

if __name__ == '__main__':
    risks = get_top_risks(config['database']['path'])
    print(f"\n🎯 Top {len(risks)} Supply Chain Risks:\n")
    for i, risk in enumerate(risks, 1):
        print(f"{i}. [{risk['severity'].upper()}] {risk['type']}")
        print(f"   {risk['explanation']}\n")
