# PMail Admin Panel

Simple web admin panel for [PMail](https://github.com/Jinnrry/PMail) mail server.

## Features

- Login with PMail admin account
- Batch create mail accounts
- View received emails per account
- View email content
- No extra dependencies - pure Flask + SQLite

## Requirements

- Python 3.8+
- Flask
- PMail SQLite database access

## Installation

```bash
pip install flask

# Configure database path and session secret
export PMAIL_DB_PATH=/opt/pmail/data/pmail.db
export SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
# If serving directly over plain HTTP, set SESSION_COOKIE_SECURE=0

python app.py
```

## Configuration

Edit `app.py` or set environment variables:

```bash
export PMAIL_DB_PATH=/path/to/pmail/data/pmail.db
export SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
export SESSION_COOKIE_SECURE=1  # default; use 0 only for direct HTTP testing
```

Default port: `8080`

## Quick Start

```bash
git clone https://github.com/YOUR_USERNAME/pmail-admin.git
cd pmail-admin
pip install flask
export SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
python app.py
```

Then open `http://your-server:8080` and login with your PMail admin account.

## PMail Password Compatibility

PMail uses a custom hash: `md5(md5(password+"pmail")+"pmail2023")`
This admin panel implements the same algorithm for password verification.

## Systemd Service

```ini
[Unit]
Description=PMail Admin Panel
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/pmail-admin
Environment=SECRET_KEY=replace-with-a-random-64-hex-character-secret
ExecStart=/usr/bin/python3 /opt/pmail-admin/app.py
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now pmail-admin
```

## License

MIT
