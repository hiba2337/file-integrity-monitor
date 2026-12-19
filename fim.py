import hashlib
import os
import time
from datetime import datetime
import json
import requests
import argparse


TELEGRAM_ERRORS = {
    401: "Authentication failed: Telegram bot token is invalid.",
    404: "Request failed: Telegram bot token format is incorrect.",
    400: "Bad request: verify chat_id or message payload.",
    403: "Access denied: bot is blocked or has not been initialized by the recipient.",
    429: "Rate limit exceeded: too many Telegram requests; reduce polling frequency.",
}


def hash_function(filePath, algorithm='sha256'):
    hash_func = hashlib.new(algorithm)
    with open(filePath, 'rb') as file:
        while True:
            chunk = file.read(65536)
            if not chunk:
                break
            hash_func.update(chunk)
    return hash_func.hexdigest()


def get_files(target_dir):
    all_files = []
    for root, _, names in os.walk(target_dir):
        for name in names:
            all_files.append(os.path.join(root, name))
    return all_files


def collect_baseline(target_dir, baseline_file):
    with open(baseline_file, "w", encoding="utf-8") as f:
        for file_path in get_files(target_dir):
            try:
                file_hash = hash_function(file_path)
            except (PermissionError, OSError):
                print(f"[SKIP] Unable to read file due to permission or I/O error: {file_path}")
                continue
            f.write(f"{file_path}|{file_hash}\n")


def load_file(baseline_path):
    hash_dict = {}
    with open(baseline_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            file_path, file_hash = line.rsplit("|", 1)
            hash_dict[file_path] = file_hash
    return hash_dict


def compare(path, old, new):
    if path in old and path in new:
        if old[path] == new[path]:
            return "unchanged"
        else:
            return "modified"
    elif path in old and path not in new:
        return "deleted"
    else:
        return "added"


def scan_folder(target_dir):
    new_dict = {}
    files = get_files(target_dir)
    for f in files:
        try:
            new_dict[f] = hash_function(f)
        except (PermissionError, OSError):
            print(f"[SKIP] Unable to read file due to permission or I/O error: {f}")
            continue
    return new_dict


def is_new_alert(path, fingerprint, reported):
    return reported.get(path) != fingerprint


def write_log(path, state):
    with open("fim.log", "a", encoding="utf-8") as log_file:
        now = datetime.now()
        log_file.write(f"{now.strftime('%Y-%m-%d %H:%M:%S')} | {state} | {path}\n")


def send_alert(config_path, message):
    if config_path is None:
        return
    try:
        with open(config_path, "r", encoding="utf-8") as file:
            data = json.load(file)
            TOKEN = data.get("TOKEN")
            CHAT_ID = data.get("CHAT_ID")
            if not TOKEN or not CHAT_ID:
                return
            try:
                url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
                response = requests.post(url, data={"chat_id": CHAT_ID, "text": message}, timeout=10)
                if not response.ok:
                    print(TELEGRAM_ERRORS.get(response.status_code, f"Telegram API error (HTTP {response.status_code})."))
            except requests.RequestException:
                print("[ERROR] Telegram notification failed due to network error or timeout.")
                return
    except FileNotFoundError:
        return
    except json.JSONDecodeError:
        print("[ERROR] Configuration file contains invalid JSON.")
        return


def main():
    parser = argparse.ArgumentParser(description="File Integrity Monitoring (FIM) utility.")
    parser.add_argument(
        "--mode",
        choices=["baseline", "monitor", "init-and-monitor"],
        required=True,
        help="Operation mode: generate baseline, monitor directory, or initialize baseline and monitor.",
    )
    parser.add_argument("--path", required=True, help="Target directory path.")
    parser.add_argument("--baseline", default="baseline.txt", help="Baseline file path.")
    parser.add_argument("--config", help="Path to JSON configuration file.")
    parser.add_argument("--interval", type=int, default=10, help="Polling interval in seconds.")
    args = parser.parse_args()
    mode = args.mode
    target_dir = os.path.abspath(args.path)
    baseline_path = os.path.abspath(args.baseline)
    config_path = args.config

    if args.interval <= 0:
        print("[ERROR] Invalid polling interval; value must be greater than zero.")
        return

    if not os.path.isdir(target_dir):
        print(f"[ERROR] Target directory does not exist: {target_dir}")
        return

    if args.config is None:
        pass
    elif os.path.isfile(args.config):
        config_path = os.path.abspath(args.config)
    else:
        print("[WARN] Configuration file not found; Telegram notifications are disabled.")

    if mode == "init-and-monitor":
        confirm = input(
            "A new baseline will be generated from the current directory state. "
            "Any prior baseline discrepancies will be discarded and cannot be recovered. "
            "Proceed with baseline creation? [Y/N]: "
        ).strip().upper()
        while True:
            if confirm == "Y":
                break
            elif confirm == "N":
                return
            else:
                print("[ERROR] Invalid input. Please enter 'Y' or 'N'.")
                confirm = input("[Y/N]: ").strip().upper()

    if mode == "baseline" or mode == "init-and-monitor":
        collect_baseline(target_dir, baseline_path)
        print("[INFO] Baseline generated successfully.")

    if mode == "monitor" or mode == "init-and-monitor":
        if not os.path.isfile(baseline_path):
            print(f"[ERROR] Baseline file not found: {baseline_path}")
            return
        file_size = os.path.getsize(baseline_path)
        if file_size == 0:
            print("[ERROR] Baseline file is empty. Initialize a baseline prior to monitoring.")
            return
        old_hash_dict = load_file(baseline_path)
        reported = {}
        while True:
            new_hash_dict = scan_folder(target_dir)
            fusion_dict = old_hash_dict.keys() | new_hash_dict.keys()
            for f in fusion_dict:
                result = compare(f, old_hash_dict, new_hash_dict)
                if result == "unchanged":
                    if f in reported:
                        reported.pop(f, None)
                        msg = f"[INFO] File restored to baseline state: {f}"
                        print(msg)
                        send_alert(config_path, msg)
                        write_log(f, "RESTORED")
                elif result == "modified":
                    TM = ("modified", new_hash_dict[f])
                    if is_new_alert(f, TM, reported):
                        reported[f] = TM
                        msg = f"[ALERT] Integrity violation detected (MODIFIED): {f}"
                        print(msg)
                        send_alert(config_path, msg)
                        write_log(f, "MODIFIED")
                elif result == "added":
                    TA = ("added", new_hash_dict[f])
                    if is_new_alert(f, TA, reported):
                        reported[f] = TA
                        msg = f"[ALERT] Unauthorized file detected (ADDED) in {target_dir}: {f}"
                        print(msg)
                        send_alert(config_path, msg)
                        write_log(f, "ADDED")
                elif result == "deleted":
                    TD = ("deleted", None)
                    if is_new_alert(f, TD, reported):
                        reported[f] = TD
                        msg = f"[ALERT] File removed (DELETED) from {target_dir}: {f}"
                        print(msg)
                        send_alert(config_path, msg)
                        write_log(f, "DELETED")

            print("[INFO] Scan cycle completed. Awaiting next interval...")
            for d in list(reported):
                if d not in fusion_dict:
                    reported.pop(d, None)
                    msg = f"[INFO] Previously added file removed prior to baseline update: {d}"
                    print(msg)
                    send_alert(config_path, msg)
                    write_log(d, "ADDED_THEN_REMOVED")
            time.sleep(args.interval)


if __name__ == "__main__":
    main()