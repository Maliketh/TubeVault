
"""
YouTube Storage System
Store any file as a YouTube video using block-based encoding with error correction.
This is a proof-of-concept project for educational purposes.

Created by: Niv Arad
Date: 2025
"""

import os
import sys
import json
import hashlib
import argparse
from pathlib import Path
from typing import Optional, Dict, List
import cv2
import numpy as np

# YouTube API stuff
try:
    from googleapiclient.discovery import build
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.http import MediaFileUpload
    from googleapiclient.errors import HttpError
    YOUTUBE_API_AVAILABLE = True
except ImportError:
    YOUTUBE_API_AVAILABLE = False
    print("Warning: YouTube API libraries not installed. Install with:")
    print("pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib")

# For downloading videos
try:
    import yt_dlp
    YT_DLP_AVAILABLE = True
except ImportError:
    YT_DLP_AVAILABLE = False
    print("Warning: yt-dlp not installed. Install with: pip install yt-dlp")

class ErrorCorrection:
    """Simple error correction using triple redundancy - each bit gets stored 3 times"""
    
    @staticmethod
    def encode_triple_redundancy(data: str) -> str:
        """Take each bit and repeat it 3 times"""
        encoded = ""
        for bit in data:
            encoded += bit * 3
        return encoded
    
    @staticmethod
    def decode_triple_redundancy(encoded_data: str) -> str:
        """Decode by taking majority vote of each group of 3 bits"""
        decoded = ""
        for i in range(0, len(encoded_data), 3):
            chunk = encoded_data[i:i+3]
            ones = chunk.count('1')
            zeros = chunk.count('0')
            decoded += '1' if ones > zeros else '0'
        return decoded

class BlockBasedEncoder:
    """Converts files to video using 12x12 pixel blocks - much more robust than pixel-by-pixel"""
    
    def __init__(self, frame_size: tuple = (1920, 1080), fps: int = 30, block_size: int = 12):
        self.frame_size = frame_size
        self.fps = fps
        self.block_size = block_size
        
        # Figure out how many blocks we can fit in each frame
        self.blocks_x = frame_size[0] // block_size
        self.blocks_y = frame_size[1] // block_size
        self.blocks_per_frame = self.blocks_x * self.blocks_y
        
        print(f"Block setup:")
        print(f"  Frame: {frame_size[0]}x{frame_size[1]}")
        print(f"  Block size: {block_size}x{block_size}")
        print(f"  Blocks per frame: {self.blocks_per_frame}")
        print(f"  Data per frame: {self.blocks_per_frame // 3} bits = {self.blocks_per_frame // 3 // 8} bytes")
    
    def encode_file(self, file_path: str, output_video: str) -> Dict:
        """Main function to convert a file to video"""
        
        print(f"Reading file: {file_path}")
        with open(file_path, 'rb') as f:
            file_data = f.read()
        
        # Get the original file's hash for later verification
        original_hash = hashlib.md5(file_data).hexdigest()
        original_size = len(file_data)
        
        # Convert file to binary string
        binary_data = ''.join(format(byte, '08b') for byte in file_data)
        print(f"Original binary: {len(binary_data)} bits")
        
        # Apply error correction - this makes the data 3x bigger but much more reliable
        corrected_data = ErrorCorrection.encode_triple_redundancy(binary_data)
        print(f"After error correction: {len(corrected_data)} bits")
        print(f"Overhead: 3.0x")
        
        # Calculate how many frames we need
        bits_per_frame = self.blocks_per_frame
        num_frames = (len(corrected_data) + bits_per_frame - 1) // bits_per_frame
        
        print(f"Creating {num_frames} frames...")
        
        # Set up video writer
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_video, fourcc, self.fps, self.frame_size)
        
        # Create each frame
        for frame_idx in range(num_frames):
            start_bit = frame_idx * bits_per_frame
            end_bit = min(start_bit + bits_per_frame, len(corrected_data))
            chunk = corrected_data[start_bit:end_bit]
            
            # Pad the last frame with zeros if needed
            chunk = chunk.ljust(bits_per_frame, '0')
            
            # Create the actual frame
            frame = self._create_frame_from_bits(chunk)
            out.write(frame)
            
            if frame_idx % 10 == 0:
                print(f"  Frame {frame_idx + 1}/{num_frames}")
        
        out.release()
        
        # Get the final video file size
        video_size = os.path.getsize(output_video)
        
        return {
            'original_size': original_size,
            'video_size': video_size,
            'original_hash': original_hash,
            'num_frames': num_frames,
            'compression_ratio': video_size / original_size
        }
    
    def _create_frame_from_bits(self, bit_string: str) -> np.ndarray:
        """Create a video frame from a string of bits using 12x12 blocks"""
        # Start with a black frame
        frame = np.zeros((self.frame_size[1], self.frame_size[0], 3), dtype=np.uint8)
        
        # For each bit, create a 12x12 block
        for block_idx, bit in enumerate(bit_string):
            if block_idx >= self.blocks_per_frame:
                break
                
            # Figure out where this block goes in the frame
            block_x = block_idx % self.blocks_x
            block_y = block_idx // self.blocks_x
            
            # Calculate the exact pixel coordinates
            start_x = block_x * self.block_size
            start_y = block_y * self.block_size
            end_x = start_x + self.block_size
            end_y = start_y + self.block_size
            
            # Color the block based on the bit value
            # 0 = black, 1 = white
            color = 0 if bit == '0' else 255
            frame[start_y:end_y, start_x:end_x] = [color, color, color]
        
        return frame

class BlockBasedDecoder:
    """Converts video back to file using the same 12x12 block approach"""
    
    def __init__(self, frame_size: tuple = (1920, 1080), block_size: int = 12):
        self.frame_size = frame_size
        self.block_size = block_size
        
        # Same block calculations as the encoder
        self.blocks_x = frame_size[0] // block_size
        self.blocks_y = frame_size[1] // block_size
        self.blocks_per_frame = self.blocks_x * self.blocks_y
    
    def decode_video(self, video_path: str, output_file: str) -> Dict:
        """Main function to convert video back to file"""
        
        print(f"Reading video: {video_path}")
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            raise ValueError(f"Could not open video: {video_path}")
        
        binary_data = ""
        frame_count = 0
        
        # Read each frame and extract the bits
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Extract bits from this frame
            frame_bits = self._extract_bits_from_frame(frame)
            binary_data += frame_bits
            frame_count += 1
            
            if frame_count % 10 == 0:
                print(f"  Processed {frame_count} frames")
        
        cap.release()
        print(f"Extracted {len(binary_data)} bits from {frame_count} frames")
        
        # Remove the error correction
        corrected_data = ErrorCorrection.decode_triple_redundancy(binary_data)
        print(f"After error correction: {len(corrected_data)} bits")
        
        # Convert back to bytes
        file_bytes = bytearray()
        for i in range(0, len(corrected_data), 8):
            byte_str = corrected_data[i:i+8]
            if len(byte_str) == 8:
                file_bytes.append(int(byte_str, 2))
        
        # Save the file
        with open(output_file, 'wb') as f:
            f.write(file_bytes)
        
        # Calculate the hash of the recovered file
        recovered_hash = hashlib.md5(file_bytes).hexdigest()
        recovered_size = len(file_bytes)
        
        return {
            'recovered_size': recovered_size,
            'recovered_hash': recovered_hash,
            'frame_count': frame_count,
            'extracted_bits': len(binary_data),
            'corrected_bits': len(corrected_data)
        }
    
    def _extract_bits_from_frame(self, frame: np.ndarray) -> str:
        """Extract binary data from a video frame using 12x12 blocks"""
        bits = ""
        
        # For each block in the frame
        for block_idx in range(self.blocks_per_frame):
            # Figure out where this block is
            block_x = block_idx % self.blocks_x
            block_y = block_idx // self.blocks_x
            
            # Calculate pixel coordinates
            start_x = block_x * self.block_size
            start_y = block_y * self.block_size
            end_x = start_x + self.block_size
            end_y = start_y + self.block_size
            
            # Extract the block
            if end_y <= frame.shape[0] and end_x <= frame.shape[1]:
                block = frame[start_y:end_y, start_x:end_x]
                
                # Calculate average brightness
                avg_brightness = np.mean(block)
                
                # Convert to bit (threshold at 128)
                bit = '1' if avg_brightness > 128 else '0'
                bits += bit
        
        return bits

class YouTubeStorage:
    """Main class that handles the YouTube integration"""
    
    def __init__(self, credentials_file: str = "credentials.json"):
        self.credentials_file = credentials_file
        self.service = None
        self.encoder = BlockBasedEncoder()
        self.decoder = BlockBasedDecoder()
        self.registry_file = "youtube_storage_registry.json"
        self.registry = self._load_registry()
        
        if YOUTUBE_API_AVAILABLE:
            self._authenticate()
        else:
            print("YouTube API not available. Please install required packages.")
    
    def _authenticate(self):
        """Set up YouTube API authentication"""
        try:
            SCOPES = ['https://www.googleapis.com/auth/youtube.upload']
            
            creds = None
            if os.path.exists('token.json'):
                creds = Credentials.from_authorized_user_file('token.json', SCOPES)
            
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                else:
                    if not os.path.exists(self.credentials_file):
                        print(f"Error: {self.credentials_file} not found!")
                        print("Please download your OAuth2 credentials from Google Cloud Console")
                        return
                    
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.credentials_file, SCOPES)
                    creds = flow.run_local_server(port=0)
                
                with open('token.json', 'w') as token:
                    token.write(creds.to_json())
            
            self.service = build('youtube', 'v3', credentials=creds)
            print(" YouTube API authentication successful")
            
        except Exception as e:
            print(f" YouTube API authentication failed: {e}")
            self.service = None
    
    def _load_registry(self) -> Dict:
        """Load the file registry"""
        if os.path.exists(self.registry_file):
            with open(self.registry_file, 'r') as f:
                return json.load(f)
        return {}
    
    def _save_registry(self):
        """Save the file registry"""
        with open(self.registry_file, 'w') as f:
            json.dump(self.registry, f, indent=2)
    
    def upload_file(self, file_path: str) -> Optional[str]:
        """Upload a file to YouTube storage"""
        
        if not self.service:
            print(" YouTube API not available")
            return None
        
        if not os.path.exists(file_path):
            print(f" File not found: {file_path}")
            return None
        
        print(f"Uploading file: {file_path}")
        
        # Convert file to video
        video_path = f"temp_{os.path.basename(file_path)}.mp4"
        print("Converting file to video...")
        
        try:
            encode_result = self.encoder.encode_file(file_path, video_path)
            print(f" Video created: {encode_result['num_frames']} frames")
        except Exception as e:
            print(f" Failed to create video: {e}")
            return None
        
        # Upload to YouTube
        print("Uploading to YouTube...")
        
        try:
            # Create video metadata
            file_name = os.path.basename(file_path)
            title = f"Storage: {file_name}"
            description = f"File: {file_path}\nSize: {encode_result['original_size']} bytes\nHash: {encode_result['original_hash']}"
            
            body = {
                'snippet': {
                    'title': title,
                    'description': description,
                    'tags': ['youtube-storage', 'file-storage', 'binary-data']
                },
                'status': {
                    'privacyStatus': 'private'
                }
            }
            
            # Upload the video
            media = MediaFileUpload(video_path, chunksize=-1, resumable=True)
            insert_request = self.service.videos().insert(
                part=','.join(body.keys()),
                body=body,
                media_body=media
            )
            
            response = None
            while response is None:
                status, response = insert_request.next_chunk()
                if status:
                    print(f"Upload progress: {int(status.progress() * 100)}%")
            
            if 'id' in response:
                video_id = response['id']
                video_url = f"https://www.youtube.com/watch?v={video_id}"
                
                # Save to registry
                self.registry[file_path] = {
                    'video_id': video_id,
                    'video_url': video_url,
                    'original_hash': encode_result['original_hash'],
                    'original_size': encode_result['original_size'],
                    'upload_date': response['snippet']['publishedAt']
                }
                self._save_registry()
                
                print(f" Upload successful!")
                print(f"  Video ID: {video_id}")
                print(f"  URL: {video_url}")
                
                # Clean up temp video
                if os.path.exists(video_path):
                    os.remove(video_path)
                
                return video_id
            else:
                print(" Upload failed: No video ID returned")
                return None
                
        except HttpError as e:
            print(f" YouTube API error: {e}")
            return None
        except Exception as e:
            print(f" Upload failed: {e}")
            return None
        finally:
            # Clean up temp video
            if os.path.exists(video_path):
                os.remove(video_path)
    
    def download_file(self, file_path: str, output_dir: str = "decoded") -> bool:
        """Download and decode a file from YouTube storage"""
        
        if not YT_DLP_AVAILABLE:
            print(" yt-dlp not available. Please install with: pip install yt-dlp")
            return False
        
        if file_path not in self.registry:
            print(f" File not found in registry: {file_path}")
            print("Available files:")
            for path in self.registry.keys():
                print(f"  - {path}")
            return False
        
        video_info = self.registry[file_path]
        video_id = video_info['video_id']
        video_url = video_info['video_url']
        
        print(f"Downloading file: {file_path}")
        print(f"Video ID: {video_id}")
        
        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        
        # Download video
        temp_video = f"temp_download_{video_id}.mp4"
        
        try:
            ydl_opts = {
                'format': 'best[height<=1080]',
                'outtmpl': temp_video,
                'quiet': True
            }
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([video_url])
            
            if not os.path.exists(temp_video):
                print(" Failed to download video")
                return False
            
            print(" Video downloaded")
            
            # Decode video to file
            print("Decoding video to file...")
            output_file = os.path.join(output_dir, os.path.basename(file_path))
            
            decode_result = self.decoder.decode_video(temp_video, output_file)
            print(f" File decoded: {decode_result['recovered_size']} bytes")
            
            # Verify file integrity
            with open(output_file, 'rb') as f:
                recovered_data = f.read()
            recovered_hash = hashlib.md5(recovered_data).hexdigest()
            
            if recovered_hash == video_info['original_hash']:
                print(" File integrity verified - perfect recovery!")
            else:
                print(" File integrity check failed - some data may be corrupted")
                print(f"  Expected hash: {video_info['original_hash']}")
                print(f"  Recovered hash: {recovered_hash}")
            
            # Clean up temp video
            if os.path.exists(temp_video):
                os.remove(temp_video)
            
            return True
            
        except Exception as e:
            print(f" Download failed: {e}")
            return False
        finally:
            # Clean up temp video
            if os.path.exists(temp_video):
                os.remove(temp_video)
    
    def list_files(self):
        """List all stored files"""
        if not self.registry:
            print("No files stored")
            return
        
        print("Stored files:")
        print("-" * 50)
        for file_path, info in self.registry.items():
            print(f"File: {file_path}")
            print(f"  Video ID: {info['video_id']}")
            print(f"  Size: {info['original_size']} bytes")
            print(f"  Uploaded: {info['upload_date']}")
            print(f"  URL: {info['video_url']}")
            print()
    
    def remove_file(self, file_path: str) -> bool:
        """Remove a file from storage (delete YouTube video)"""
        
        if file_path not in self.registry:
            print(f" File not found in registry: {file_path}")
            return False
        
        if not self.service:
            print(" YouTube API not available")
            return False
        
        video_id = self.registry[file_path]['video_id']
        
        try:
            self.service.videos().delete(id=video_id).execute()
            del self.registry[file_path]
            self._save_registry()
            print(f" File removed: {file_path}")
            return True
        except Exception as e:
            print(f" Failed to remove file: {e}")
            return False

def main():
    """Command line interface"""
    
    parser = argparse.ArgumentParser(description="YouTube Storage System")
    parser.add_argument("command", choices=["upload", "download", "list", "remove"], 
                       help="Command to execute")
    parser.add_argument("file_path", nargs="?", help="File path for upload/download/remove")
    parser.add_argument("--output-dir", default="decoded", help="Output directory for downloads")
    parser.add_argument("--credentials", default="credentials.json", help="YouTube API credentials file")
    
    args = parser.parse_args()
    
    # Initialize storage system
    storage = YouTubeStorage(args.credentials)
    
    if args.command == "upload":
        if not args.file_path:
            print("Error: File path required for upload")
            return
        
        video_id = storage.upload_file(args.file_path)
        if video_id:
            print(f" File uploaded successfully!")
        else:
            print(" Upload failed")
    
    elif args.command == "download":
        if not args.file_path:
            print("Error: File path required for download")
            return
        
        success = storage.download_file(args.file_path, args.output_dir)
        if success:
            print(f" File downloaded to {args.output_dir}/")
        else:
            print(" Download failed")
    
    elif args.command == "list":
        storage.list_files()
    
    elif args.command == "remove":
        if not args.file_path:
            print("Error: File path required for remove")
            return
        
        success = storage.remove_file(args.file_path)
        if not success:
            print(" Remove failed")

if __name__ == "__main__":
    main()