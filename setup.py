#!/usr/bin/env python3
"""
Setup script for YouTube Storage System
"""

import os
import sys
import subprocess

def install_requirements():
    """Install required packages"""
    print("Installing required packages...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✓ All packages installed successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ Failed to install packages: {e}")
        return False

def check_credentials():
    """Check if credentials file exists"""
    if os.path.exists("credentials.json"):
        print("✓ credentials.json found")
        return True
    else:
        print("✗ credentials.json not found")
        print("Please download your OAuth2 credentials from Google Cloud Console")
        print("and save as 'credentials.json' in this directory")
        return False

def create_directories():
    """Create necessary directories"""
    os.makedirs("decoded", exist_ok=True)
    print("✓ Created 'decoded' directory")

def main():
    """Main setup function"""
    print("YouTube Storage System - Setup")
    print("=" * 40)
    
    # Install requirements
    if not install_requirements():
        return
    
    # Create directories
    create_directories()
    
    # Check credentials
    credentials_ok = check_credentials()
    
    print("\n" + "=" * 40)
    print("Setup Complete!")
    print("=" * 40)
    
    if credentials_ok:
        print("✓ System ready to use!")
        print("\nTry uploading a file:")
        print("  python youtube_storage.py upload your_file.txt")
    else:
        print("⚠ Please add credentials.json to complete setup")
        print("\nSteps to get credentials:")
        print("1. Go to https://console.cloud.google.com/")
        print("2. Create/select a project")
        print("3. Enable YouTube Data API v3")
        print("4. Create OAuth 2.0 credentials")
        print("5. Download as 'credentials.json'")

if __name__ == "__main__":
    main()



