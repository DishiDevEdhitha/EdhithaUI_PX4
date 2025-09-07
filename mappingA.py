import cv2
import os
import subprocess
from pathlib import Path

# CONFIG
SOURCE_DIR = Path("/home/edhitha/DCIM/test_cam/images")
COMPRESSED_DIR = Path("/home/edhitha/DCIM/test_cam/Mapping")
REMOTE_USER = "aahil"
REMOTE_HOST = "192.168.1.30"
REMOTE_DIR = r"/Users/aahil/Edhitha/compressed_map"
JPEG_QUALITY = 40

COMPRESSED_DIR.mkdir(exist_ok=True)

def compress_new_images():
    print("Compressing Images")
    for img_path in SOURCE_DIR.glob("*.jpg"):
        compressed_path = COMPRESSED_DIR / img_path.name

        # Skip if already compressed
        if compressed_path.exists():
            continue

        # Compress image
        image = cv2.imread(str(img_path))
        if image is None:
            print(f"[!] Could not read {img_path}")
            continue

        cv2.imwrite(str(compressed_path), image, [int(cv2.IMWRITE_JPEG_QUALITY), JPEG_QUALITY])
        print(f"[✓] Compressed {img_path.name}")

def rsync_to_remote():
        print("Sending Compressed images")
        files = os.listdir(COMPRESSED_DIR)

        for file in files:
            file_path = os.path.join(COMPRESSED_DIR, file)
            remote_path = f"{REMOTE_USER}@{REMOTE_HOST}:{REMOTE_DIR}"

            # Run scp for each file
            print(f"[i] Uploading {file} to {remote_path}...")
            result = subprocess.run(["scp", file_path, remote_path])

            if result.returncode == 0:
                print(f"[i] Uploaded {file} successfully.")
            else:
                print(f"[!] Failed to upload {file}")

def main():
    compress_new_images()
    rsync_to_remote()

if __name__ == "__main__":
    main()
