# File Encoder 2.4.1

**YOUR FILES. YOUR RULES.**

![Version](https://img.shields.io/badge/version-2.4.1-FFD500)
![Platform](https://img.shields.io/badge/platform-Windows-0078D6)
![Python](https://img.shields.io/badge/Python-3776AB)
![Encryption](https://img.shields.io/badge/encryption-AES--256--GCM-FFD500)

File Encoder is a desktop application for local file and folder encryption with a modern yellow-and-black interface.

## Features

- AES-256-GCM authenticated encryption
- Scrypt password-based key derivation
- Streaming encryption for large files
- File and folder encryption
- Batch processing
- Drag & Drop support
- Password generator
- Progress, speed and ETA
- Operation cancellation
- Dark and light themes
- Legacy FENC1/FENC2 decryption
- FENC3/FENC4 encryption formats
- Local processing without uploading files to external servers

## What's new in 2.4.1

- Fixed the "Too many objects" error when selecting a single file.
- Improved compatibility with native file selection dialogs.
- Updated the repository with current application source code.
- Verified file and folder encryption and decryption on Windows.
- Preserved the existing encryption formats and interface.

## Download

Download the latest Windows executable:

https://github.com/pasha-udin/FileEndcoder/releases/latest

No Python installation is required when using the executable.

## Run from source

```powershell
git clone https://github.com/pasha-udin/FileEndcoder.git
cd FileEndcoder
py -m pip install -r requirements.txt
py main.py
```

## Build

Run:

```powershell
.\build_windows.bat
```

The executable will be available at:

`dist/FileEncoder.exe`

## Technologies

- Python
- HTML / CSS / JavaScript
- PyWebView
- Cryptography
- PyInstaller

## Security

All encryption operations are performed locally.

Use strong, randomly generated passwords. Lost passwords cannot be recovered. Always verify successful decryption before deleting original files.

This project has not undergone an independent security audit.

## Developer

Myash

---

**FILE ENCODER — YOUR FILES. YOUR RULES.**