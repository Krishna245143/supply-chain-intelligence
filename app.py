"""
Interactive Dashboard - Real-time Supply Chain Intelligence
"""
import dash
from dash import dcc, html, Input, Output
import dash_bootstrap_components as dbc
import plotly.graph_objs as go
import plotly.express as px
import pandas as pd
import yaml
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ml_models.demand_forecaster import generate_forecasts_for_all_products
from ai_agent.risk_analyzer import get_top_risks
from optimization.reorder_optimizer import generate_reorder_recommendations

# Load config
with open('config/config.yaml', 'r') as f:
    config = yaml.safe_load(f)

# Initialize Dash app
app = dash.Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])
app.title = "Supply Chain Intelligence Platform"

# Layout
app.layout = dbc.Container([
    dbc.Row([
        dbc.Col([
            html.H1("🎯 AI-Powered Supply Chain Intelligence", 
                   className="text-center mb-4 mt-4"),
            html.H5("Real-time Analytics | ML Forecasting | AI Risk Detection | Optimization",
                   className="text-center text-muted mb-4")
        ])
    ]),
    
    # KPI Cards
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    html.H4("Total Inventory Value", className="card-title"),
                    html.H2(id="total-inventory-value", className="text-primary"),
                    html.P("Across all warehouses", className="text-muted")
                ])
            ], className="mb-3")
        ], width=3),
        
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    html.H4("Critical Risks", className="card-title"),
                    html.H2(id="critical-risks", className="text-danger"),
                    html.P("Requiring immediate action", className="text-muted")
                ])
            ], className="mb-3")
        ], width=3),
        
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    html.H4("Potential Savings", className="card-title"),
                    html.H2(id="potential-savings", className="text-success"),
                    html.P("From optimization", className="text-muted")
                ])
            ], className="mb-3")
        ], width=3),
        
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    html.H4("Active Orders", className="card-title"),
                    html.H2(id="active-orders", className="text-info"),
                    html.P("Last 24 hours", className="text-muted")
                ])
            ], className="mb-3")
        ], width=3),
    ]),
    
    # Main Content Tabs
    dbc.Tabs([
        # Tab 1: Overview
        dbc.Tab([
            dbc.Row([
                dbc.Col([
                    dcc.Graph(id="inventory-by-warehouse")
                ], width=6),
                dbc.Col([
                    dcc.Graph(id="order-trends")
                ], width=6),
            ], className="mt-3"),
            
            dbc.Row([
                dbc.Col([
                    dcc.Graph(id="stock-status-distribution")
                ], width=6),
                dbc.Col([
                    dcc.Graph(id="vendor-performance")
                ], width=6),
            ], className="mt-3"),
        ], label="📊 Overview"),
        
        # Tab 2: AI Risk Analysis
        dbc.Tab([
            dbc.Row([
                dbc.Col([
                    html.H4("🚨 Critical Risk Alerts", className="mt-3 mb-3"),
                    html.Div(id="risk-alerts")
                ], width=12)
            ])
        ], label="🤖 AI Risk Analysis"),
        
        # Tab 3: ML Forecasting
        dbc.Tab([
            dbc.Row([
                dbc.Col([
                    html.H4("🔮 Demand Forecast", className="mt-3 mb-3"),
                    dcc.Dropdown(
                        id="product-selector",
                        placeholder="Select a product",
                        className="mb-3"
                    ),
                    dcc.Graph(id="demand-forecast-chart")
                ], width=12)
            ])
        ], label="🔮 ML Forecasting"),
        
        # Tab 4: Optimization
        dbc.Tab([
            dbc.Row([
                dbc.Col([
                    html.H4("📦 Reorder Recommendations", className="mt-3 mb-3"),
                    html.Div(id="reorder-recommendations")
                ], width=12)
            ])
        ], label="⚙️ Optimization"),
    ]),
    
    # Auto-refresh
    dcc.Interval(
        id='interval-component',
        interval=30*1000,  # 30 seconds
        n_intervals=0
    )
    
], fluid=True, style={'backgroundColor': '#f8f9fa'})

# Callbacks
@app.callback(
    [Output("total-inventory-value", "children"),
     Output("critical-risks", "children"),
     Output("potential-savings", "children"),
     Output("active-orders", "children")],
    [Input("interval-component", "n_intervals")]
)
def update_kpis(n):
    data_path = config['database']['path']
    
    try:
        # Read data
        inventory_df = pd.read_parquet(f"{data_path}/inventory")
        orders_df = pd.read_parquet(f"{data_path}/orders")
        
        # Total inventory value
        latest_inventory = inventory_df.sort_values('timestamp').groupby('product_id').last()
        total_value = (latest_inventory['quantity'] * latest_inventory['unit_cost']).sum()
        
        # Critical risks
        risks = get_top_risks(data_path)
        critical_count = len([r for r in risks if r['severity'] == 'critical'])
        
        # Potential savings
        recommendations = generate_reorder_recommendations(data_path)
        total_savings = sum([r['potential_savings'] for r in recommendations])
        
        # Active orders
        orders_df['timestamp'] = pd.to_datetime(orders_df['timestamp'])
        recent_orders = orders_df[orders_df['timestamp'] > (pd.Timestamp.now() - pd.Timedelta(days=1))]
        active_count = len(recent_orders)
        
        return (
            f"₹{total_value:,.0f}",
            str(critical_count),
            f"₹{total_savings:,.0f}",
            str(active_count)
        )
    except:
        return "Loading...", "0", "₹0", "0"

@app.callback(
    Output("inventory-by-warehouse", "figure"),
    [Input("interval-component", "n_intervals")]
)
def update_inventory_chart(n):
    try:
        inventory_df = pd.read_parquet(f"{config['database']['path']}/inventory")
        latest = inventory_df.sort_values('timestamp').groupby(['warehouse', 'product_id']).last()
        warehouse_totals = latest.groupby('warehouse')['total_value'].sum().reset_index()
        
        fig = px.bar(warehouse_totals, x='warehouse', y='total_value',
                     title='Inventory Value by Warehouse',
                     labels={'total_value': 'Total Value (₹)', 'warehouse': 'Warehouse'},
                     color='total_value',
                     color_continuous_scale='Blues')
        fig.update_layout(showlegend=False)
        return fig
    except:
        return go.Figure().add_annotation(text="Waiting for data...", showarrow=False)

@app.callback(
    Output("order-trends", "figure"),
    [Input("interval-component", "n_intervals")]
)
def update_order_trends(n):
    try:
        orders_df = pd.read_parquet(f"{config['database']['path']}/orders")
        orders_df['timestamp'] = pd.to_datetime(orders_df['timestamp'])
        orders_df['date'] = orders_df['timestamp'].dt.date
        
        daily_orders = orders_df.groupby('date').agg({
            'order_id': 'count',
            'total_amount': 'sum'
        }).reset_index()
        
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=daily_orders['date'], y=daily_orders['total_amount'],
                                mode='lines+markers', name='Revenue',
                                line=dict(color='green', width=3)))
        fig.update_layout(title='Daily Order Revenue Trend',
                         xaxis_title='Date', yaxis_title='Revenue (₹)')
        return fig
    except:
        return go.Figure().add_annotation(text="Waiting for data...", showarrow=False)

@app.callback(
    Output("stock-status-distribution", "figure"),
    [Input("interval-component", "n_intervals")]
)
def update_stock_status(n):
    try:
        inventory_df = pd.read_parquet(f"{config['database']['path']}/inventory")
        latest = inventory_df.sort_values('timestamp').groupby('product_id').last()
        status_counts = latest['stock_status'].value_counts().reset_index()
        status_counts.columns = ['status', 'count']
        
        colors = {'out_of_stock': '#FF4444', 'low_stock': '#FFA500', 
                 'normal': '#4CAF50', 'overstock': '#2196F3'}
        
        fig = px.pie(status_counts, values='count', names='status',
                    title='Stock Status Distribution',
                    color='status', color_discrete_map=colors)
        return fig
    except:
        return go.Figure().add_annotation(text="Waiting for data...", showarrow=False)

@app.callback(
    Output("vendor-performance", "figure"),
    [Input("interval-component", "n_intervals")]
)
def update_vendor_performance(n):
    try:
        vendors_df = pd.read_parquet(f"{config['database']['path']}/vendors")
        latest = vendors_df.sort_values('timestamp').groupby('vendor_id').last()
        top_vendors = latest.nlargest(10, 'vendor_rating')
        
        fig = px.bar(top_vendors, x='vendor_name', y='vendor_rating',
                    title='Top 10 Vendor Performance Ratings',
                    labels={'vendor_rating': 'Rating', 'vendor_name': 'Vendor'},
                    color='vendor_rating',
                    color_continuous_scale='Greens')
        fig.update_layout(showlegend=False)
        return fig
    except:
        return go.Figure().add_annotation(text="Waiting for data...", showarrow=False)

@app.callback(
    Output("risk-alerts", "children"),
    [Input("interval-component", "n_intervals")]
)
def update_risk_alerts(n):
    try:
        risks = get_top_risks(config['database']['path'], limit=15)
        
        if not risks:
            return dbc.Alert("No critical risks detected. System operating normally.", color="success")
        
        alerts = []
        severity_colors = {'critical': 'danger', 'high': 'warning', 'medium': 'info', 'low': 'secondary'}
        
        for risk in risks:
            alert = dbc.Alert([
                html.H5(f"{risk['type'].upper().replace('_', ' ')}", className="alert-heading"),
                html.P(risk['explanation']),
                html.Hr(),
                html.P(f"Severity: {risk['severity'].upper()}", className="mb-0")
            ], color=severity_colors.get(risk['severity'], 'info'), className="mb-2")
            alerts.append(alert)
        
        return alerts
    except Exception as e:
        return dbc.Alert(f"Loading risk data... {str(e)}", color="info")

@app.callback(
    Output("product-selector", "options"),
    [Input("interval-component", "n_intervals")]
)
def update_product_dropdown(n):
    try:
        orders_df = pd.read_parquet(f"{config['database']['path']}/orders")
        products = orders_df[['product_id', 'product_name']].drop_duplicates()
        return [{'label': f"{row['product_name']} ({row['product_id']})", 
                'value': row['product_id']} 
                for _, row in products.head(20).iterrows()]
    except:
        return []

@app.callback(
    Output("demand-forecast-chart", "figure"),
    [Input("product-selector", "value")]
)
def update_forecast(product_id):
    if not product_id:
        return go.Figure().add_annotation(text="Select a product to see forecast", showarrow=False)
    
    try:
        forecasts = generate_forecasts_for_all_products(config['database']['path'])
        
        if product_id not in forecasts:
            return go.Figure().add_annotation(text="Insufficient data for forecast", showarrow=False)
        
        forecast_data = forecasts[product_id]['forecast']
        days = list(range(1, len(forecast_data) + 1))
        
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=days, y=forecast_data,
                                mode='lines+markers',
                                name='Forecasted Demand',
                                line=dict(color='blue', width=3)))
        fig.update_layout(title=f'30-Day Demand Forecast for {product_id}',
                         xaxis_title='Days', yaxis_title='Predicted Demand (Units)')
        return fig
    except Exception as e:
        return go.Figure().add_annotation(text=f"Error: {str(e)}", showarrow=False)

@app.callback(
    Output("reorder-recommendations", "children"),
    [Input("interval-component", "n_intervals")]
)
def update_reorder_recs(n):
    try:
        recommendations = generate_reorder_recommendations(config['database']['path'])
        
        if not recommendations:
            return dbc.Alert("No reorder recommendations at this time.", color="info")
        
        recs = []
        urgency_colors = {'CRITICAL': 'danger', 'HIGH': 'warning', 'MEDIUM': 'info', 'LOW': 'secondary'}
        
        for rec in recommendations[:10]:
            card = dbc.Card([
                dbc.CardHeader(f"{rec['product_name']} - {rec['warehouse']} "
                              f"[{rec['urgency']}]",
                              style={'backgroundColor': f"var(--bs-{urgency_colors[rec['urgency']]})",
                                     'color': 'white'}),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.P(f"Current Qty: {rec['current_quantity']} units"),
                            html.P(f"Reorder Point: {rec['reorder_point']} units"),
                            html.P(f"Recommended Order: {rec['recommended_order_quantity']} units"),
                        ], width=4),
                        dbc.Col([
                            html.P(f"Avg Daily Demand: {rec['avg_daily_demand']} units"),
                            html.P(f"Lead Time: {rec['lead_time_days']} days"),
                            html.P(f"Unit Cost: ₹{rec['unit_cost']}"),
                        ], width=4),
                        dbc.Col([
                            html.P(f"Total Cost: ₹{rec['total_order_cost']:,.0f}"),
                            html.P(f"Potential Savings: ₹{rec['potential_savings']:,.0f}", 
                                  style={'color': 'green', 'fontWeight': 'bold'}),
                            html.P(f"Vendor: {rec['best_vendor']['vendor_name'] if rec['best_vendor'] else 'N/A'}"),
                        ], width=4),
                    ])
                ])
            ], className="mb-3")
            recs.append(card)
        
        return recs
    except Exception as e:
        return dbc.Alert(f"Loading recommendations... {str(e)}", color="info")

if __name__ == '__main__':
    print("🚀 Starting Supply Chain Intelligence Dashboard...")
    print(f"📊 Dashboard will be available at: http://localhost:{config['dashboard']['port']}")
    app.run_server(
        host=config['dashboard']['host'],
        port=config['dashboard']['port'],
        debug=config['dashboard']['debug']
    )
