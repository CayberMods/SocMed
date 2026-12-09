<div align="center">
<h1>SOCMED - Social Media Link Finder</h1>
</div>

<div align="center">
<img src="img/icon.png" width="200">
</div>

<p align="center">
  <img src="https://img.shields.io/badge/version-2.1-blueviolet.svg?style=for-the-badge">
  <img src="https://img.shields.io/badge/python-3.8%2B-green.svg?style=for-the-badge">
  <img src="https://img.shields.io/badge/license-MIT-red.svg?style=for-the-badge">
  <img src="https://img.shields.io/badge/platform-linux%20%7C%20windows-lightgrey?style=for-the-badge">
  <img src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg?style=for-the-badge">
</p>

<p align="center">
  <b>Advanced Social Media Link Discovery & Broken Link Hijacking Detection Tool</b><br>
  <i>Find, verify, and analyze social media links across 15+ platforms with automatic vulnerability detection</i>
</p>

---

## Table of Contents

- [Overview](#overview)
- [What is Broken Link Hijacking?](#what-is-broken-link-hijacking)
- [Features](#features)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Telegram Bot Mode](#telegram-bot-mode)
- [Broken Link Detection](#broken-link-detection)
- [Database & History](#database--history)
- [Proxy Support](#proxy-support)
- [Custom Rules](#custom-rules)
- [Rich Terminal UI](#rich-terminal-ui)
- [Color Support](#color-support)
- [Results & Interpretation](#results--interpretation)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [Disclaimer](#disclaimer)
- [Resources](#resources)
- [Acknowledgments](#acknowledgments)
- [License](#License)

---

## Overview

**SOCMED v2.1** is an advanced tool for discovering, verifying, and analyzing social media links on websites. It is specifically designed to help cybersecurity professionals identify potential **Broken Link Hijacking** vulnerabilities through automated validation.

### What is Broken Link Hijacking?

**Broken Link Hijacking** is an exploitation technique where an attacker takes advantage of social media links that are no longer active (broken/dead links). When a website has links to a social media account that has been deleted or deactivated:

- An attacker can re-register that username
- Hijack the website's visitor traffic
- Carry out phishing or further attacks
- Damage the company's reputation and brand trust

### Use Cases

- Security auditing & penetration testing
- OSINT (Open Source Intelligence) gathering
- Brand protection monitoring
- Vulnerability assessment
- Digital footprint analysis
- Compliance checking

---

## Features

| Feature | Description | Status |
|---------|-------------|--------|
| **Multi-Platform** | Supports 15+ social media platforms | Yes |
| **Broken Link Detection** | Automatically identifies broken/dead links | Yes |
| **Database Storage** | SQLite database for scan history | Yes |
| **Proxy Support** | HTTP/HTTPS proxy with authentication | Yes |
| **Rate Limiting** | Automatic rate limiting to avoid detection | Yes |
| **User-Agent Rotation** | Random User-Agent for each request | Yes |
| **Hex Color Support** | True Color & 256 color terminal display | Yes |
| **Rich Terminal UI** | Panels, tables, badges, and live progress powered by Rich | Yes |
| **Telegram Bot Mode** | Run scans and manage results from Telegram with `--telegram-run` | Yes |
| **Concurrent Processing** | Multi-threaded for maximum speed | Yes |
| **Custom Rules** | YAML-based custom search rules | Yes |
| **Multiple Export Formats** | JSON, CSV, TXT, and SQLite | Yes |
| **Progress Bar** | Real-time visual progress indicator | Yes |
| **Redirect Handling** | Automatic redirect following | Yes |
| **Selective Scanning** | Choose specific platforms or scan all | Yes |
| **Verbose Mode** | Detailed debugging information | Yes |
| **Scan History** | View and analyze past scans | Yes |

---

## Installation

### Prerequisites

```bash
# Python 3.8 or later
python --version

# Install pip
pip --version
```

Clone Repository

```bash
# Clone the repository
git clone https://github.com/CayberMods/SocMed.git
cd SocMed
```

Install Dependencies

```bash
# Install all required packages
pip install -r requirements.txt
```
---

## Configuration

config/config.yaml

Create your local config from the example, then edit it:

```bash
cp config/config.example.yaml config/config.yaml
```

```yaml
proxy:
  enabled: false
  type: http
  host: 1.1.1.1
  port: 8080
  username: "cm"
  password: "cm"

rate_limit:
  enabled: true
  time_window: 60
  max_requests: 50
  auto_adjust: true

user_agents:
  - "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
  - "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
  - "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
  - "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
  - "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0"

database:
  enabled: true
  path: scans.db
```

Using Config

```bash
python socmed.py -l domains.txt -config config/config.yaml -all
```

`config/config.yaml` is gitignored because it can contain a real bot token and proxy credentials. Keep the example file in sync and never commit the local config.

For the Telegram bot token, whitelist, and startup flow, see [Telegram Bot Mode](#telegram-bot-mode).

---

## Usage

Basic Usage

```bash
python socmed.py -l <domains.txt> [OPTIONS]
```

Usage Examples

Scan All Platforms

```bash
python socmed.py -l domains.txt -all
```

Scan Specific Platforms

```bash
# Scan Instagram & Telegram only
python socmed.py -l domains.txt -ig -tele

# Scan Instagram, YouTube, Twitter
python socmed.py -l domains.txt -ig -yt -tw
```

With Custom Rules

```bash
python socmed.py -l domains.txt -custom custom_rules.yaml -v
```

With Proxy

```bash
python socmed.py -l domains.txt -all --proxy http://user:pass@127.0.0.1:8080
```

Export Results

```bash
# JSON export
python socmed.py -l domains.txt -all --json -o results

# CSV export
python socmed.py -l domains.txt -all --csv -o results

# Save to database
python socmed.py -l domains.txt -all --db
```

View History

```bash
python socmed.py --history
```

Test Color Support

```bash
python socmed.py --test-colors
```

Run as Telegram Bot

```bash
python socmed.py --telegram-run -config config/config.yaml
```

Full Parameter List

Parameter Shorthand Description Default
- --list -l Domain list file (required) 
- --output -o Output results file 
- --timeout -t Request timeout (seconds) 10
- --workers -w Number of concurrent workers 20
- --verbose -v Verbose mode False
- --quiet  Hide errors and progress False
- --version  Show version 
- --test-colors  Test color support 
- --json  Export results to JSON False
- --csv  Export results to CSV False
- --db  Save results to database False
- --history  Show scan history False
- --telegram-run  Run the Telegram bot controller False
- --proxy  Proxy URL 
- --config  Configuration file (YAML) 
- --instagram -ig Scan Instagram False
- --telegram -tele Scan Telegram False
- --youtube -yt Scan YouTube False
- --tiktok -tt Scan TikTok False
- --twitter -tw Scan Twitter/X False
- --facebook -fb Scan Facebook False
- --linkedin -in Scan LinkedIn False
- --github -gh Scan GitHub False
- --reddit -rd Scan Reddit False
- --discord -dc Scan Discord False
- --spotify -sp Scan Spotify False
- --medium -md Scan Medium False
- --twitch -tc Scan Twitch False
- --all -all Scan all platforms False
- --custom-method -custom Custom rules YAML file 

Supported Platforms

- Platform Flag Detection Pattern Broken Detection
- Instagram -ig instagram.com/[username] Yes
- Telegram -tele t.me/[username] Yes
- YouTube -yt youtube.com/@[channel] Yes
- TikTok -tt tiktok.com/@[username] Yes
- Twitter/X -tw twitter.com/[username] Yes
- Facebook -fb facebook.com/[username] Yes
- LinkedIn -in linkedin.com/in/[username] Yes
- GitHub -gh github.com/[username] Yes
- Reddit -rd reddit.com/user/[username] Yes
- Discord -dc discord.gg/[invite] Yes
- Spotify -sp open.spotify.com/[id] Yes
- Medium -md medium.com/@[username] Yes
- Twitch -tc twitch.tv/[username] Yes

---

## Telegram Bot Mode

SOCMED can run as a Telegram bot controller. The same scanning engine, broken link detection, proxy, rate limiting, and export logic run in the background, while the bot gives you an inline-button menu and a set of slash commands from any Telegram client.

### Requirements

- `python-telegram-bot` (already listed in `requirements.txt`)
- A bot token from [@BotFather](https://t.me/BotFather)
- `subfinder` in `PATH` if you want to use the subfinder feature (the scan itself does not need it)
- Outbound internet access from the host running the bot

### Optional External Tool: subfinder

`subfinder` is not a Python package. It is a Go binary maintained by ProjectDiscovery, so it cannot be installed from `requirements.txt` or with `pip`. SOCMED only calls the installed binary as an external process and does not bundle or redistribute it.

- License: MIT
- Copyright: ProjectDiscovery, Inc.
- Invoking an MIT-licensed binary as an external tool does not copy or redistribute its source
- If you redistribute the `subfinder` binary yourself, include its MIT license text
- Users install `subfinder` on their own machine; `requirements.txt` stays Python-only

Install options:

```bash
go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest
```

```bash
brew install subfinder
```

Verify the binary is on `PATH`:

```bash
subfinder -version
```

### Configure the Bot

Create the local config from the example and fill the `telegram` block:

```bash
cp config/config.example.yaml config/config.yaml
```

```yaml
telegram:
  enabled: true
  bot_token: "123456789:AAExampleTokenFromBotFather"
  chat_id: null
  allowed_users: []

domain_file: "domains.txt"

platforms:
  - all

timeout: 10
workers: 20

proxy:
  enabled: false
  type: http
  host: 127.0.0.1
  port: 8080
  username: ""
  password: ""

rate_limit:
  enabled: true
  time_window: 60
  max_requests: 50
  auto_adjust: true

subfinder:
  enabled: true
  recursive: false
  output: "domain.txt"
```

Field notes:

- `telegram.bot_token` — required. The controller reads this first and exits if it is empty.
- `telegram.chat_id` — optional, reserved for a fixed chat identifier. The bot replies to whichever chat sends the command.
- `telegram.allowed_users` — empty list means any Telegram user can use the bot. Add numeric Telegram user IDs to restrict access to a whitelist.
- `platforms` — default platform list for scans when `/scan` is used without arguments.
- `domain_file` — file loaded automatically on startup if it exists.
- `subfinder.recursive` — default recursive mode for subdomain discovery.
- Proxy, rate limit, timeout, workers, and user agents are the same options used by the CLI scanner.

### Run the Bot

```bash
python socmed.py --telegram-run -config config/config.yaml
```

`-config` is required for `--telegram-run`. Without it the controller refuses to start:

```text
FAIL  Config file required for Telegram mode. Use -config config.yaml
```

You can also launch the controller module directly:

```bash
python telegram_c2.py config/config.yaml
```

When run directly, the config path defaults to `config/config.yaml` if no argument is supplied.

Successful startup prints the SOCMED banner, the config path, and the runtime settings, then starts polling Telegram:

```text
 INFO  Config  config/config.yaml
 INFO  User data directory  user_data/
 OK    Bot started. Press Ctrl+C to stop
 INFO  Runtime settings  timeout 30s · max retries 3 · isolated user data
```

### Using the Bot

1. Open your bot in Telegram and send `/start`.
2. The main menu appears with inline buttons: **Start Scan**, **Status**, **History**, **Domains**, **Upload File**, **Subfinder**, **Recursive toggle**, **Saved Files**, **Config**, and **Help**.
3. Load targets using one of these methods:
   - Send a `.txt` file containing domains, one per line.
   - Paste multiple domains in one message, one per line.
   - Send a single domain or URL, which clears the previous list and runs `subfinder` against that target.
4. Start a scan with `/scan`, the **Start Scan** button, or choose platforms through the inline selection menu.
5. Monitor with `/status`, then collect output with `/export`, `/history`, or `/broken`.

All per-user data is isolated under `user_data/<chat_id>/`:

```text
user_data/<chat_id>/
├── domains/
├── results/
└── subdomains/
```

### Bot Command Reference

| Command | Description |
|---------|-------------|
| `/start` | Main menu with inline buttons |
| `/help` | Command list and usage tips |
| `/scan` | Start a scan with the currently selected platforms |
| `/scan all` | Start a scan against all platforms |
| `/scan instagram twitter github` | Start a scan against named platforms only |
| `/status` | Show scan or subfinder progress |
| `/stop` | Stop the running scan or subfinder job |
| `/clear` | Clear loaded domains and saved domain/subdomain files |
| `/domains` | Show the current domain list |
| `/subfinder` | Show subfinder instructions and how to start a run |
| `/subfinder recursive` | Toggle recursive subdomain mode |
| `/load` | Load saved domains for this chat |
| `/saved` | List saved files for this chat |
| `/delete <filename>` | Delete a saved file |
| `/export` | Export scan results |
| `/history` | Show scan history |
| `/broken` | Show broken links from the last scan |
| `/config` | Show active proxy, rate limit, domains, platforms, and recursive state |

Data sent by the bot is saved per Telegram chat ID, so multiple authorized users can work independently without sharing domain lists or results.

---

## Broken Link Detection

How It Works

SOCMED v2.1 uses intelligent detection algorithms to verify if social media links are active or broken:

1. HTTP Status Code Check - Detects 404, 410, and other error codes
2. Content Analysis - Parses HTML for error messages and patterns
3. Title Verification - Checks for "Page Not Found" and similar titles
4. Meta Tag Inspection - Analyzes OG tags for error indicators
5. Element Detection - Searches for error-specific HTML elements

Detection Methods by Platform

Platform Detection Methods
- Instagram Status code, title check, meta tags, error keywords
- Twitter/X Status code, title check, error keywords
- YouTube Status code, title check, iframe detection
- Facebook Status code, title check, meta tags, error keywords
- LinkedIn Status code, title check, H1 tags, error keywords
- GitHub Status code, title check, error keywords
- Discord Status code, title check, invite validation
- TikTok Status code, title check, content analysis
- Telegram Status code, title check, content analysis

Real Output Example

```
[BROKEN-INSTAGRAM] https://instagram.com/deleteduser -> https://site.com - HTTP 404
[ACTIVE-INSTAGRAM] https://instagram.com/activeuser -> https://site.com
[BROKEN-TWITTER] https://twitter.com/suspendedaccount -> https://site.com - Content Check: Error keywords found
[ACTIVE-TWITTER] https://twitter.com/realuser -> https://site.com
[BROKEN-YOUTUBE] https://youtube.com/@deletedchannel -> https://site.com - HTTP 404
```

---

## Database & History

Database Features

- · SQLite Storage - Lightweight, portable database
- · Scan History - Track all past scans
- · Timestamps - Record when each link was found
- · Metadata - Store status, platform, response times
- · Query Support - View and filter historical data

View History

```bash
# Show recent scans
python socmed.py --history

# Output example:
# 2026-07-07 10:30:45 | example.com | instagram | https://instagram.com/user
# 2026-07-07 10:30:46 | example.com | twitter | https://twitter.com/user
```

Database Schema

```sql
CREATE TABLE scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT,
    domain TEXT,
    status INTEGER,
    platform TEXT,
    link TEXT,
    server TEXT,
    response_time REAL
);
```

---

## Proxy Support

Proxy Configuration

SOCMED supports HTTP/HTTPS proxies with authentication:

```bash
# Basic proxy
python socmed.py -l domains.txt -all --proxy http://127.0.0.1:8080

# Authenticated proxy
python socmed.py -l domains.txt -all --proxy http://user:pass@127.0.0.1:8080

# HTTPS proxy
python socmed.py -l domains.txt -all --proxy https://127.0.0.1:8080
```

Proxy Configuration in config/config.yaml

```yaml
proxy:
  enabled: true
  type: http
  host: 127.0.0.1
  port: 8080
  username: "username"
  password: "password"
```

---

## Custom Rules 

YAML File Format

```yaml
- name: platform_name
  description: Optional description
  creator: YourName
  color: '#HEXCODE'
  regex:
    - 'regex_pattern_1'
    - 'regex_pattern_2'
```

Example custom_rules.yaml

```yaml
# Custom rules for additional platforms
- name: instagram
  description: Find Instagram profiles
  creator: CayberMods
  color: '#E4405F'
  regex:
    - 'instagram\.com\/([a-zA-Z0-9_\.]+)'
    - 'instagr\.am\/([a-zA-Z0-9_\.]+)'

- name: twitter
  description: Find Twitter profiles
  creator: CayberMods
  color: '#1DA1F2'
  regex:
    - 'twitter\.com\/([a-zA-Z0-9_]+)'
    - 'x\.com\/([a-zA-Z0-9_]+)'

- name: threads
  description: Find Threads profiles
  creator: CayberMods
  color: '#FF0080'
  regex:
    - 'threads\.net\/(@[a-zA-Z0-9_\.]+)'

- name: bluesky
  description: Find Bluesky profiles
  creator: CayberMods
  color: '#1185FE'
  regex:
    - 'bsky\.app\/profile\/([a-zA-Z0-9_\.]+)'
```

Using Custom Rules

```bash
# Scan with custom rules
python socmed.py -l domains.txt -custom custom_rules.yaml -all

# Verbose for debugging
python socmed.py -l domains.txt -custom custom_rules.yaml -v
```

---

## Rich Terminal UI

SOCMED v2.1 ships a full Rich-powered interface. The scanning engine, loading logic, and processing pipeline are unchanged — only the presentation layer got the upgrade.

What you get:

- · Gradient banner with randomized neon palette on every launch
- · Color-coded status badges (`INFO`, `OK`, `WARN`, `FAIL`, `DBG`)
- · Live progress bar with spinner, counter, and elapsed time
- · Rounded summary tables for platform stats and discovered links
- · Broken/active link verification with per-link streaming output
- · Rich history table for `--history`
- · Hex swatch preview for `--test-colors`

Example startup:

```bash
python socmed.py -l domains.txt -all
```

Output shape:

```text
╭────────────────────────────── SOCMED ───────────────────────────────╮
│   $$$$$$\   ...                                                     │
│   SOCMED  v2.1  •  CayberMods  •  social media link discovery       │
╰─────────────────────────────────────────────────────────────────────╯

 INFO  Loaded 12 domains  domains.txt
 INFO  Platforms  instagram, telegram, youtube, ... 
 INFO  Processing 12 domains  20 workers
 ⠹ Scanning ━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━  8/12  •  00:03
  ❯ 200  https://example.com  nginx  0.42s
      └ INSTAGRAM  https://instagram.com/example
```

The progress bar, rate limiting, threading, broken link detection, exports, and database writes behave exactly as before.

---

## Color Support

True Color (24-bit)

Supported terminals:

- · iTerm2
- · VS Code Terminal
- · Windows Terminal
- · GNOME Terminal
- · Konsole
- · Kitty
- · Alacritty
- · WezTerm

256 Color Mode

Fallback for terminals that don't support True Color:

- · xterm-256color
- · Most SSH clients
- · Legacy terminals

Test Color Support

```bash
python socmed.py --test-colors
```

Output:

```
Testing color support...
True color supported

Testing hex colors:
████ #FF0000 RGB(255, 0, 0)
████ #00FF00 RGB(0, 255, 0)
████ #0000FF RGB(0, 0, 255)
████ #FF00FF RGB(255, 0, 255)
████ #FFFF00 RGB(255, 255, 0)
████ #00FFFF RGB(0, 255, 255)
████ #FF6B6B RGB(255, 107, 107)
████ #4ECDC4 RGB(78, 205, 196)
```

---

## Results & Interpretation

Status Codes

- Code Description
- 200 Website active, link found
- 301-302 Redirect, followed automatically
- 303 See Other redirect
- 400 Bad Request
- 401 Unauthorized
- 403 Forbidden
- 404 Not Found
- 500 Internal Server Error
- 502 Bad Gateway
- 503 Service Unavailable

---

## Troubleshooting

Connection Issues

```bash
# Increase timeout
python socmed.py -l domains.txt -all -t 30

# Reduce workers
python socmed.py -l domains.txt -all -w 5

# Use proxy
python socmed.py -l domains.txt -all --proxy http://127.0.0.1:8080
```

Color Issues

```bash
# Test color support
python socmed.py --test-colors

# Force 256 colors
export TERM=xterm-256color
python socmed.py -l domains.txt -all

# Disable colors
export NO_COLOR=1
python socmed.py -l domains.txt -all
```

YAML Issues

```bash
# Check YAML syntax
python -c "import yaml; yaml.safe_load(open('custom_rules.yaml'))"

# Verbose mode for debugging
python socmed.py -l domains.txt -custom custom_rules.yaml -v
```

Rate Limiting

```bash
# Disable rate limiting
# Edit config/config.yaml: rate_limit.enabled: false

# Adjust rate limits
# Edit config/config.yaml: rate_limit.max_requests: 20
```

Database Issues

```bash
# Reset database
rm scans.db
python socmed.py -l domains.txt -all --db

# Check database
sqlite3 scans.db "SELECT * FROM scans;"
```

---

## Contributing

We warmly welcome contributions from the community!

How to Contribute

1. Fork the repository
2. Create a new branch: git checkout -b feature/AmazingFeature
3. Commit your changes: git commit -m 'Add AmazingFeature'
4. Push to the branch: git push origin feature/AmazingFeature
5. Open a Pull Request

Areas That Need Contribution

- · Bug fixes & issue reporting
- · New features & enhancements
- · Documentation & tutorials
- · UI/UX improvements
- · Performance optimization
- · Security improvements
- · New platform support

- [!] but the contribution here is not available yet, I just listed it for the future.

- Source Code: [Source Code](https://drive.google.com/drive/folders/18A-I2DPSZQ7OiwZ9ZGtwD7e9EhsKf12X)

---

## Disclaimer

```
IMPORTANT: This tool was created for EDUCATIONAL purposes and ETHICAL SECURITY TESTING.
```

Use of this tool:

Permitted:

- · On websites you have permission to test
- · For legitimate purposes such as security auditing
- · Must comply with applicable laws

Prohibited:

- · For illegal or malicious activity
- · For disrupting website operations
- · For unauthorized access

The author is not responsible for:

- · Use of this tool for illegal purposes
- · Any damage or loss incurred
- · Legal violations committed by users

By using this tool, you agree to:

- · Take full responsibility for your use of the tool
- · Comply with all applicable laws and regulations
- · Use this tool ethically and responsibly

---

## Resources

Official Documentation

- · Python Official Docs
- · Requests Library
- · Colorama Docs
- · YAML Specification

Security Resources

- · OWASP Broken Link Hijacking
- · HackerOne Reports
- · Bug Bounty Tips

---

## Acknowledgments

- · Python Community - For an amazing programming language
- · Requests Team - For a powerful HTTP library
- · Colorama Developers - For terminal color support
- · Rich Developers - For panels, tables, and live terminal rendering
- · Security Researchers - For sharing knowledge and best practices
- · Open Source Community - For tools and inspiration

---

Version History

Version Date Changes
- 2.1 2026-12-09 UI refresh: Rich panels, tables, badges, live progress, redesigned banner
- 2.0 2026-07-07 Major update: Database, Proxy, Broken Link Detection, Export formats
- 1.0 2026-06-22 Initial release with basic features

What's New in v2.1

- · Rich-powered terminal interface with gradient banner
- · Rounded tables for platform statistics and discovered links
- · Summary tables for scan history
- · Live progress bar with spinner, counter, and elapsed time
- · Color-coded status badges and platform tags
- · Streaming broken/active link verification output
- · Hex swatch preview on `--test-colors`
- · `--version` flag
- · Full Telegram Bot Mode documentation with config, startup, commands, and per-user storage
- · Loading, processing, exports, and database behavior unchanged

What's New in v2.0

- · SQLite database for scan history
- · Proxy support with authentication
- · Advanced broken link detection
- · JSON, CSV export formats
- · Rate limiting
- · User-Agent rotation
- · Progress bar
- · Enhanced color support
- · Comprehensive logging
- · Config file support

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

Copyright (c) 2026 CayberMods

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

---

<p align="center">
  <b>Made with love for the cybersecurity community</b><br>
  <i>Stay safe, stay secure, stay ethical!</i>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Keep%20Calm-Code%20On-blue?style=flat-square">
  <img src="https://img.shields.io/badge/Stay%20Ethical-Hack%20Responsibly-green?style=flat-square">
</p>
