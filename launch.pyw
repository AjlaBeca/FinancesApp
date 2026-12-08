"""Windowed desktop entry point. No terminal or external browser."""
import os
import traceback

from desktop import desktop_data_dir, main

try:
    result = main()
except Exception:
    data = desktop_data_dir()
    data.mkdir(parents=True, exist_ok=True)
    report = data / 'desktop-error.log'
    report.write_text(traceback.format_exc(), encoding='utf-8')
    if os.name == 'nt':
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, 'Could not open Finances. Details: ' + str(report),
                                        'Finances', 0x10)
    result = 1
raise SystemExit(result)
