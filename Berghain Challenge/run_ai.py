#!/usr/bin/env python3
"""
Simple runner for Berghain Challenge AI
One-command execution with automatic setup
"""

import sys
import subprocess
import os
from pathlib import Path

def main():
    """Main runner function"""
    print("🤖 Berghain Challenge AI Runner")
    print("=" * 40)
    
    # Check if requirements are installed
    try:
        import torch
        import transformers
        print("✓ Dependencies found")
    except ImportError:
        print("📦 Installing dependencies...")
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "-r", "requirements.txt"
        ])
        print("✓ Dependencies installed")
    
    # Check proxy server
    try:
        import requests
        response = requests.get("http://localhost:8080/health", timeout=2)
        print("✓ Proxy server running")
    except:
        print("⚠️  Proxy server not found!")
        print("Please start with: node proxy.js")
        choice = input("Continue anyway? (y/n): ").lower().strip()
        if choice not in ['y', 'yes']:
            return
    
    # Choose version
    print("\nChoose AI version:")
    print("1. Full version (detailed logging)")
    print("2. Lite version (faster, optimized)")
    
    choice = input("Enter choice (1-2): ").strip()
    
    if choice == "2":
        script = "berghain_ai_lite.py"
        print("🚀 Starting lite AI player...")
    else:
        script = "berghain_ai_player.py"
        print("🚀 Starting full AI player...")
    
    # Run the selected script
    try:
        subprocess.run([sys.executable, script], check=True)
    except subprocess.CalledProcessError as e:
        print(f"❌ AI player failed: {e}")
    except KeyboardInterrupt:
        print("\n⏹️  Stopped by user")

if __name__ == "__main__":
    main()
