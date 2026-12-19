# File Integrity Monitor

A command-line File Integrity Monitoring (FIM) utility written in Python that detects unauthorized file changes using SHA-256 hashes. It helps defenders and students spot tampering, track restorations, and maintain an audit trail.

## Features
- Detects modified, deleted and added files using SHA-256 hashes
- Alerts in the console, in a log file (`fim.log`) and on Telegram
- Sends each alert only once (no repeated alerts)
- Command-line interface (argparse)

## How it works
1. **Baseline**: the tool stores a SHA-256 hash for every file in a folder.
2. **Monitor**: every few seconds it scans the folder again and compares with the baseline.
3. **Alert**: any difference is reported as `MODIFIED`, `DELETED` or `ADDED`.

<Add your use case diagram here as an image.>

## Installation
```
git clone  https://github.com/hiba2337/file-integrity-monitor.git
cd file-integrity-monitor
pip install -r requirements.txt
```

## Usage
Create a baseline:
`python fim.py --mode baseline --path ./test_files`

Monitor a folder:
`python fim.py --mode monitor --path ./test_files --baseline baseline.txt`

Create a baseline and monitor:
`
python fim.py --mode init-and-monitor --path ./test_files`

| Option | Description |
|---|---|
| `--mode` | `baseline`, `monitor` or `init-and-monitor` |
| `--path` |Path to the target directory to monitor (required) |
| `--baseline` | Path to the baseline file `(default: baseline.txt)` |
| `--config` | Path to the Telegram JSON configuration file (optional)|
| `--interval` | Polling interval in seconds between scans (default: 10) |

## Telegram alerts (optional)
1. Create a bot via @BotFather on Telegram and copy the bot token.

2. Obtain your target CHAT_ID (for example, using a bot API lookup or a Telegram ID utility).

3. Copy config.example.json to config.json and fill in your TOKEN and CHAT_ID.

4. Run the tool with --config config.json. If the file is missing, misnamed, or invalid JSON, Telegram alerts remain disabled with a warning.

**Never share or commit your token.**


## Known limitations
- init-and-monitor prompts for confirmation and overwrites the baseline after user approval.

Moving or renaming the monitored directory requires generating a new baseline.

- Alerts include local file paths and are transmitted to Telegram when enabled.

- The baseline file is stored in plain text without cryptographic integrity protection.

- Keep baseline.txt and fim.log outside the monitored folder to avoid noise or self-triggering.

## Future improvements
- Protect the baseline file with HMAC or digital signatures.

- Add additional notification channels (Discord webhooks, email, Slack).

- Add automated unit tests with pytest and JSON baseline support.

## Credits
<Idea inspired by the video "Hashing Algorithms + Coding up a File Integrity Monitor (FIM) | CYBER SECURITY PROJECTS" by <Josh Madakor>

## License
MIT
