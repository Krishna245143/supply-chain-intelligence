#!/bin/bash

echo "🚀 Setting up Supply Chain Intelligence System..."

# Create directory structure
echo "📁 Creating directories..."
mkdir -p data_generator
mkdir -p data_processing
mkdir -p ml_models
mkdir -p ai_agent
mkdir -p optimization
mkdir -p dashboard/components
mkdir -p config
mkdir -p data/processed
mkdir -p checkpoints
mkdir -p models

# Create __init__.py files
touch data_generator/__init__.py
touch data_processing/__init__.py
touch ml_models/__init__.py
touch ai_agent/__init__.py
touch optimization/__init__.py
touch dashboard/components/__init__.py

# Install Python dependencies
echo "📦 Installing Python packages..."
pip install -r requirements.txt

# Download Kafka (if not already installed)
if [ ! -d "kafka_2.13-3.6.0" ]; then
    echo "📥 Downloading Apache Kafka..."
    wget https://downloads.apache.org/kafka/3.6.0/kafka_2.13-3.6.0.tgz
    tar -xzf kafka_2.13-3.6.0.tgz
    rm kafka_2.13-3.6.0.tgz
    echo "✅ Kafka downloaded"
else
    echo "✅ Kafka already installed"
fi

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Start Kafka: ./run_kafka.sh"
echo "2. In a new terminal, start data generator: python data_generator/kafka_producer.py"
echo "3. In a new terminal, start Spark processor: python data_processing/spark_processor.py"
echo "4. In a new terminal, start dashboard: python dashboard/app.py"
echo "5. Open browser: http://localhost:8050"
