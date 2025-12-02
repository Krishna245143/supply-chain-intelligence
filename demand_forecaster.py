"""
ML Demand Forecasting - LSTM-based demand prediction
"""
import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler
from tensorflow.keras.models import Sequential, load_model
from tensorflow.keras.layers import LSTM, Dense, Dropout
from tensorflow.keras.callbacks import EarlyStopping
import os
import pickle
import yaml

# Load config
with open('config/config.yaml', 'r') as f:
    config = yaml.safe_load(f)

class DemandForecaster:
    def __init__(self, lookback_days=90, forecast_horizon=30):
        self.lookback_days = lookback_days
        self.forecast_horizon = forecast_horizon
        self.scaler = MinMaxScaler()
        self.model = None
        self.is_trained = False
        
    def prepare_data(self, df):
        """Prepare time series data for LSTM"""
        # Aggregate daily demand by product
        daily_demand = df.groupby(['product_id', 'timestamp'])['quantity'].sum().reset_index()
        daily_demand['timestamp'] = pd.to_datetime(daily_demand['timestamp'])
        daily_demand = daily_demand.sort_values('timestamp')
        
        # Create sequences
        X, y = [], []
        
        for product_id in daily_demand['product_id'].unique():
            product_data = daily_demand[daily_demand['product_id'] == product_id]['quantity'].values
            
            if len(product_data) < self.lookback_days + self.forecast_horizon:
                continue
            
            # Normalize
            scaled_data = self.scaler.fit_transform(product_data.reshape(-1, 1))
            
            # Create sequences
            for i in range(len(scaled_data) - self.lookback_days - self.forecast_horizon):
                X.append(scaled_data[i:i+self.lookback_days])
                y.append(scaled_data[i+self.lookback_days:i+self.lookback_days+self.forecast_horizon])
        
        return np.array(X), np.array(y)
    
    def build_model(self, input_shape):
        """Build LSTM model"""
        model = Sequential([
            LSTM(128, activation='relu', return_sequences=True, input_shape=input_shape),
            Dropout(0.2),
            LSTM(64, activation='relu', return_sequences=False),
            Dropout(0.2),
            Dense(32, activation='relu'),
            Dense(self.forecast_horizon)
        ])
        
        model.compile(optimizer='adam', loss='mse', metrics=['mae'])
        return model
    
    def train(self, df, epochs=50, batch_size=32):
        """Train the forecasting model"""
        print("📊 Preparing training data...")
        X, y = self.prepare_data(df)
        
        if len(X) == 0:
            print("⚠️  Not enough data to train. Need at least 120 days of data.")
            return False
        
        # Reshape for LSTM
        y = y.reshape(y.shape[0], -1)
        
        # Split train/val
        split = int(0.8 * len(X))
        X_train, X_val = X[:split], X[split:]
        y_train, y_val = y[:split], y[split:]
        
        print(f"✅ Training data prepared: {X_train.shape[0]} samples")
        
        # Build model
        self.model = self.build_model((X_train.shape[1], X_train.shape[2]))
        
        # Train
        early_stop = EarlyStopping(monitor='val_loss', patience=5, restore_best_weights=True)
        
        print("🚀 Training model...")
        history = self.model.fit(
            X_train, y_train,
            validation_data=(X_val, y_val),
            epochs=epochs,
            batch_size=batch_size,
            callbacks=[early_stop],
            verbose=1
        )
        
        self.is_trained = True
        print("✅ Model trained successfully!")
        return True
    
    def predict(self, recent_data):
        """Predict future demand"""
        if not self.is_trained or self.model is None:
            return self._generate_baseline_forecast(recent_data)
        
        # Prepare input
        scaled_input = self.scaler.transform(recent_data.reshape(-1, 1))
        scaled_input = scaled_input.reshape(1, self.lookback_days, 1)
        
        # Predict
        prediction = self.model.predict(scaled_input, verbose=0)
        
        # Inverse transform
        forecast = self.scaler.inverse_transform(prediction.reshape(-1, 1))
        return forecast.flatten()
    
    def _generate_baseline_forecast(self, recent_data):
        """Generate baseline forecast using simple methods"""
        # Use moving average and trend
        mean = np.mean(recent_data)
        trend = (recent_data[-1] - recent_data[0]) / len(recent_data)
        
        forecast = []
        for i in range(self.forecast_horizon):
            value = mean + (trend * i) + np.random.normal(0, mean * 0.1)
            forecast.append(max(0, value))
        
        return np.array(forecast)
    
    def get_forecast_for_product(self, product_id, historical_df):
        """Get forecast for specific product"""
        product_data = historical_df[historical_df['product_id'] == product_id]['quantity'].values
        
        if len(product_data) < self.lookback_days:
            # Not enough history, use simple forecast
            recent = product_data[-min(30, len(product_data)):]
            return self._generate_baseline_forecast(recent)
        
        recent = product_data[-self.lookback_days:]
        return self.predict(recent)
    
    def save_model(self, path='models/demand_forecaster'):
        """Save model and scaler"""
        os.makedirs(path, exist_ok=True)
        
        if self.model:
            self.model.save(f'{path}/lstm_model.h5')
        
        with open(f'{path}/scaler.pkl', 'wb') as f:
            pickle.dump(self.scaler, f)
        
        print(f"✅ Model saved to {path}")
    
    def load_model(self, path='models/demand_forecaster'):
        """Load model and scaler"""
        try:
            self.model = load_model(f'{path}/lstm_model.h5')
            
            with open(f'{path}/scaler.pkl', 'rb') as f:
                self.scaler = pickle.load(f)
            
            self.is_trained = True
            print(f"✅ Model loaded from {path}")
            return True
        except Exception as e:
            print(f"⚠️  Could not load model: {e}")
            return False

def generate_forecasts_for_all_products(data_path):
    """Generate forecasts for all products"""
    print("🔮 Generating demand forecasts...")
    
    # Read processed data
    try:
        df = pd.read_parquet(f"{data_path}/orders")
    except:
        print("⚠️  No order data available yet")
        return {}
    
    forecaster = DemandForecaster()
    
    # Try to load existing model
    if not forecaster.load_model():
        # Train new model if enough data
        if len(df) > 1000:
            forecaster.train(df)
            forecaster.save_model()
    
    # Generate forecasts
    forecasts = {}
    for product_id in df['product_id'].unique()[:20]:  # Top 20 products
        forecast = forecaster.get_forecast_for_product(product_id, df)
        forecasts[product_id] = {
            'forecast': forecast.tolist(),
            'total_predicted_demand': float(forecast.sum()),
            'avg_daily_demand': float(forecast.mean())
        }
    
    print(f"✅ Generated forecasts for {len(forecasts)} products")
    return forecasts

if __name__ == '__main__':
    forecasts = generate_forecasts_for_all_products(config['database']['path'])
    print("\nSample forecast:")
    if forecasts:
        product_id = list(forecasts.keys())[0]
        print(f"{product_id}: {forecasts[product_id]}")
