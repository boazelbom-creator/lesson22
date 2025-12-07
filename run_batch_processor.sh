#!/bin/bash

# Batch Document Processor Runner
# This script sets up the environment and runs the batch processor

# Check if API key is provided as argument
if [ -z "$1" ]; then
    echo "Usage: ./run_batch_processor.sh <ANTHROPIC_API_KEY>"
    echo "Or: export ANTHROPIC_API_KEY='your-key' && ./run_batch_processor.sh"
    exit 1
fi

# Set the API key
export ANTHROPIC_API_KEY="$1"

# Run the batch processor
python3 /mnt/c/courseAI/lesson22/main.py
