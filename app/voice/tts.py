"""Offline text-to-speech through the espeak-ng binary (has a Bengali voice 'bn').

Quality is robotic. The browser's own on-device speechSynthesis is tried first by the frontend;
this endpoint is the Python fallback. If espeak-ng is not installed we say so honestly.
"""
import shutil
import subprocess
import tempfile
import os


def available():
    return shutil.which("espeak-ng") is not None or shutil.which("espeak") is not None


def synthesize(text, lang="bn"):
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe:
        return None
    fd, path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        subprocess.run([exe, "-v", lang, "-s", "135", "-w", path, text[:400]],
                       check=True, timeout=15, capture_output=True)
        with open(path, "rb") as f:
            return f.read()
    except (subprocess.SubprocessError, OSError):
        return None
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
