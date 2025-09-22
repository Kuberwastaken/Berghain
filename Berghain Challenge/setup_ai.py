#!/usr/bin/env python3
"""
Setup and run script for Berghain Challenge AI Player
"""

import subprocess
import sys
import os
import logging
from pathlib import Path

def check_python_version():
    """Check if Python version is compatible"""
    if sys.version_info < (3.8, 0):
        print("Error: Python 3.8 or higher is required")
        return False
    print(f"✓ Python {sys.version} detected")
    return True

def install_requirements():
    """Install required packages"""
    print("Installing required packages...")
    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "-r", "requirements.txt"
        ])
        print("✓ Requirements installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ Failed to install requirements: {e}")
        return False

def check_gpu():
    """Check GPU availability"""
    try:
        import torch
        if torch.cuda.is_available():
            gpu_count = torch.cuda.device_count()
            gpu_name = torch.cuda.get_device_name(0) if gpu_count > 0 else "Unknown"
            print(f"✓ GPU available: {gpu_name} ({gpu_count} device(s))")
            return True
        else:
            print("⚠ No GPU detected - will use CPU (slower)")
            return False
    except ImportError:
        print("⚠ PyTorch not installed yet")
        return False

def check_proxy_server():
    """Check if the proxy server is running"""
    import requests
    try:
        response = requests.get("http://localhost:8080/health", timeout=5)
        if response.status_code == 200:
            print("✓ Proxy server is running")
            return True
    except:
        pass
    
    print("⚠ Proxy server not detected at localhost:8080")
    print("Make sure to start the proxy server with: node proxy.js")
    return False

def create_directories():
    """Create necessary directories"""
    directories = ["game_logs", "model_cache"]
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
    print("✓ Directories created")

def run_ai_player():
    """Run the AI player"""
    print("\n" + "="*60)
    print("STARTING BERGHAIN CHALLENGE AI PLAYER")
    print("="*60)
    
    try:
        from berghain_ai_player import BerghainAIPlayer
        
        # Initialize and run
        player = BerghainAIPlayer()
        results = player.play_game()
        
        return results["success"]
        
    except Exception as e:
        print(f"✗ Failed to run AI player: {e}")
        return False

def main():
    """Main setup and run function"""
    print("Berghain Challenge AI Player Setup")
    print("=" * 40)
    
    # Pre-flight checks
    if not check_python_version():
        return False
    
    # Install requirements
    if not install_requirements():
        return False
    
    # Post-install checks
    check_gpu()
    create_directories()
    
    # Check proxy server
    proxy_running = check_proxy_server()
    
    # Offer to start AI player
    if proxy_running:
        print("\nAll checks passed! Ready to start AI player.")
        choice = input("Start playing now? (y/n): ").lower().strip()
        if choice in ['y', 'yes']:
            return run_ai_player()
    else:
        print("\nSetup complete. Start the proxy server first:")
        print("  node proxy.js")
        print("\nThen run the AI player:")
        print("  python berghain_ai_player.py")
    
    return True

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\nSetup interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"Setup failed: {e}")
        sys.exit(1)
