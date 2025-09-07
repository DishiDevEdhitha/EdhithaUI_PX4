import subprocess
import time
import pickle
import csv
import os

LOCAL_PATH = "/home/dishita/Desktop/edhitha_ui-main/test_cam/cam_wps.pickle"
CSV_PATH = "/home/dishita/Desktop/edhitha_ui-main/Data/Test/results.csv"

last_data = None  # store last snapshot

def load_pickle():
    if not os.path.exists(LOCAL_PATH):
        return []
    try:
        with open(LOCAL_PATH, "rb") as f:
            return pickle.load(f)
    except Exception as e:
        print(f"[!] Failed to load pickle: {e}")
        return []

def read_existing_csv():
    if not os.path.exists(CSV_PATH):
        return []
    try:
        with open(CSV_PATH, "r", newline="") as csvfile:
            reader = csv.DictReader(csvfile)
            return list(reader)
    except Exception as e:
        print(f"[!] Failed to read existing CSV: {e}")
        return []

def write_csv(data, mode="w"):
    """Write or append to CSV."""
    fieldnames = ["file", "lat", "lon", "alt", "head", "yaw", "time"]
    try:
        with open(CSV_PATH, mode, newline="") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            if mode == "w":
                writer.writeheader()
            writer.writerows(data)
    except Exception as e:
        print(f"[!] Error writing CSV: {e}")

def convert_to_csv(data):
    global last_data

    if not data:
        return

    # detect if data completely new (overwrite) or partially new (append)
    if last_data is not None:
        if data == last_data:
            # No change
            print("[=] No change detected, skipping write.", flush=True)
            return
        elif last_data and data[:len(last_data)] == last_data:
            # Append only new rows
            new_rows = []
            for idx, item in enumerate(data[len(last_data):], start=len(last_data)):
                try:
                    lat, lon, alt, head, yaw, timestamp = item[:6]
                except ValueError:
                    print(f"[!] Skipping malformed item: {item}")
                    continue
                new_rows.append({
                    "file": f"image{idx:03d}",
                    "lat": float(lat),
                    "lon": float(lon),
                    "alt": alt,
                    "head": head,
                    "yaw": yaw,
                    "time": timestamp
                })
            if new_rows:
                print(f"[+] Appending {len(new_rows)} new rows.", flush=True)
                write_csv(new_rows, mode="a")
            last_data = data
            return

    # Completely new dataset (overwrite)
    rows = []
    for idx, item in enumerate(data):
        try:
            lat, lon, alt, head, yaw, timestamp = item[:6]
        except ValueError:
            print(f"[!] Skipping malformed item: {item}")
            continue
        rows.append({
            "file": f"image{idx:03d}",
            "lat": lat,
            "lon": lon,
            "alt": alt,
            "head": head,
            "yaw": yaw,
            "time": timestamp
        })

    print(f"[✓] Overwriting CSV with {len(rows)} rows.", flush=True)
    write_csv(rows, mode="w")
    last_data = data

def main():
    print("[*] Starting sync and convert loop...", flush=True)
    while True:
        data = load_pickle()
        convert_to_csv(data)
        time.sleep(1)

if __name__ == "__main__":
    print("WOOOW")
    main()
