# FilePilot Pro 3.0 • Windows x64 preview

Extract the ZIP. Open FilePilot.exe as a regular user. Try a folder of copies first. The executable is unsigned. SHA256.txt contains its SHA-256. Do not turn off security protections.

1. Browse to a local personal folder or drop it on the window. Scan only reads loose files in that folder. Files in subfolders are left alone.
2. Choose Category, Extension, Year / Month or Size. Use Rules & automation for filename patterns like Invoice*.pdf=Office and semicolon-separated exclusions. Category rules apply to Category and Year / Month. Other modes use their own layouts. Unknown files are skipped unless matched by a rule. Scripts, partial downloads, protected files and links are excluded where detected.
3. Check the destination. Select visible checks only visible rows. Only checked rows currently visible are affected. Open confirmation details to see every path. Existing names receive a suffix. Close editors and finish downloads before moving. Avoid cloud sync, shared folders, active projects and system folders.
4. Duplicates compares nonempty loose files by size and SHA-256. The first name in alphabetical order stays. Selected extra copies move to Duplicate Review. This does not reclaim disk space or delete files.
5. Bulk rename uses a prefix and ascending numbers. Press Enter after changing the prefix. Storage shows recognized loose files only. Details lists totals, skipped names and empty directories. Excel export includes all filtered rows, not just checked rows.
6. Undo history is per folder and Windows account. Choose the original source folder, then select rows to restore. A changed file or occupied original path blocks recovery. Empty directories remain. The local SQLite journal in the app's local data directory records paths and hashes, not file contents. Keep separate backups. Closing during operations is blocked. After a crash inspect Undo history and both paths.
7. Optional timed refresh runs only while Organizer stays open with nothing selected. No background service or automatic file moves. No network required. Settings include a dark theme and optional Hindi navigation and guidance. Other controls are in English. No detection of password-protected contents. Exclude sensitive names manually.

Developer build: Python 3.12 x64, python -m pip install -r requirements.txt, python -m unittest -v test_engine, python smoke.py, python -m PyInstaller --onefile --windowed --name FilePilot filepilot.py.
Uses Qt for Python (PySide6 Essentials, LGPLv3, https://download.qt.io/official_releases/QtForPython/), openpyxl (MIT) and PyInstaller. Source and rebuild instructions are provided in the FilePilot directory on the filepilot-pro branch. You can rebuild with a compatible replacement Qt library.
