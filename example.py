#!/usr/bin/env python3
"""
Example usage of YouTube Storage System
"""

import os
from youtube_storage import YouTubeStorage

def create_test_file():
    """Create a test file for demonstration"""
    test_content = """Hello YouTube Storage System!

This is a test file to demonstrate the YouTube storage system.
It can store any type of file using 12x12 block encoding with error correction.

Features:
- Universal file support (any file type)
- Error correction with triple redundancy
- Compression resistant encoding
- Real YouTube API integration
- File integrity verification

Special characters: !@#$%^&*()_+-=[]{}|;':\",./<>?
Numbers: 0123456789

This file will be stored in a YouTube video and can be perfectly recovered!
"""
    
    with open("test_file.txt", "w") as f:
        f.write(test_content)
    
    print("✓ Created test_file.txt")
    return "test_file.txt"

def main():
    """Example usage"""
    print("YouTube Storage System - Example")
    print("=" * 40)
    
    # Check if credentials exist
    if not os.path.exists("credentials.json"):
        print("✗ credentials.json not found!")
        print("Please run setup.py first or add your YouTube API credentials")
        return
    
    # Initialize storage system
    print("Initializing YouTube Storage System...")
    storage = YouTubeStorage()
    
    if not storage.service:
        print("✗ YouTube API not available")
        return
    
    # Create test file
    test_file = create_test_file()
    
    print(f"\n1. Uploading {test_file} to YouTube...")
    video_id = storage.upload_file(test_file)
    
    if video_id:
        print("✓ Upload successful!")
        
        print(f"\n2. Listing stored files...")
        storage.list_files()
        
        print(f"\n3. Downloading {test_file} from YouTube...")
        success = storage.download_file(test_file, "decoded/")
        
        if success:
            print("✓ Download successful!")
            print("Check the 'decoded/' directory for the recovered file")
            
            # Compare files
            print(f"\n4. Comparing original and recovered files...")
            with open(test_file, 'r') as f:
                original = f.read()
            
            with open(f"decoded/{test_file}", 'r') as f:
                recovered = f.read()
            
            if original == recovered:
                print("✓ Perfect recovery - files are identical!")
            else:
                print("⚠ Files differ - some data may be corrupted")
                print(f"Original length: {len(original)}")
                print(f"Recovered length: {len(recovered)}")
        
        print(f"\n5. Cleaning up...")
        # Remove from storage (optional)
        # storage.remove_file(test_file)
        
        # Clean up test file
        if os.path.exists(test_file):
            os.remove(test_file)
        
        print("✓ Example completed!")
    else:
        print("✗ Upload failed")

if __name__ == "__main__":
    main()



