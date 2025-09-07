import cv2
import os
import time
import subprocess
import threading
from pathlib import Path

# CONFIGURATION
SOURCE_DIR = Path("/home/edhitha/DCIM/test_cam/images")
COMPRESSED_DIR = Path("/home/edhitha/DCIM/test_cam/mapping/images")
REMOTE_USER = "aahil"
REMOTE_HOST = "192.168.1.30"
REMOTE_DIR = "/Users/aahil/Edhitha/compressed_map"
JPEG_QUALITY = 40

# Create dirs if they don't exist
COMPRESSED_DIR.mkdir(parents=True, exist_ok=True)

# =========================
# IMAGE COMPRESSION THREAD
# =========================
def compress_new_images():
    print("[COMPRESSOR] Started.")
    while True:
        for img_path in SOURCE_DIR.glob("*.jpg"):
            compressed_path = COMPRESSED_DIR / img_path.name
            if not compressed_path.exists():
                image = cv2.imread(str(img_path))
                if image is None:
                    print(f"[!] Could not read {img_path}")
                    continue
                cv2.imwrite(str(compressed_path), image, [int(cv2.IMWRITE_JPEG_QUALITY), JPEG_QUALITY])
                print(f"[✓] Compressed: {img_path.name}")
        time.sleep(1)  # Check every 1 second

# =========================
# RSYNC TRANSFER THREAD
# =========================
def rsync_sender():
    print("[SENDER] Started.")
    while True:
        try:
            subprocess.run([
                "rsync", "-avz", "--remove-source-files",
                f"{COMPRESSED_DIR}/",
                f"{REMOTE_USER}@{REMOTE_HOST}:{REMOTE_DIR}"
            ], check=True)
            print("[SENDER] rsync complete.")
        except subprocess.CalledProcessError as e:
            print(f"[X] rsync failed: {e}")
        time.sleep(3)  # Wait before next rsync cycle

# =========================
# MAIN
# =========================
if __name__ == "__main__":
    compressor_thread = threading.Thread(target=compress_new_images, daemon=True)
    #sender_thread = threading.Thread(target=rsync_sender, daemon=True)

    compressor_thread.start()
    #sender_thread.start()

    # Keep main thread alive
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        print("\n[!] Stopping...")
