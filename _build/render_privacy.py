"""One privacy policy per conference, from the shared text in privacy_src.html.

    python _build/render_privacy.py <output folder>

Writes <folder>/<brand>/privacy.pdf. Copy each one to home/assets/ in its own repo.
PEC is paused since December 23 2026 and is no longer listed. Every brand names only itself, plus one line saying which
other conferences the same company runs, because the newsletter and the data are shared.
"""
import pathlib
import subprocess
import sys
import tempfile

BRANDS = {
    "sreday": ("SREday", "sreday.com", "mark@sreday.com"),
    "llmday": ("LLMday", "llmday.com", "mark@llmday.com"),
    "platformday": ("PLATFORMday", "platformday.com", "mark@platformday.com"),
}
CHROMES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def print_all(out, name, texts):
    """Print one PDF per brand: {brand: html} -> <out>/<brand>/<name>.pdf"""
    chrome = next(c for c in CHROMES if pathlib.Path(c).exists())
    jobs = []
    for key, html in texts.items():
        folder = out / key
        folder.mkdir(parents=True, exist_ok=True)
        page = folder / f"{name}.html"
        page.write_text(html, encoding="utf-8")
        profile = tempfile.mkdtemp(prefix=f"{name}-")
        jobs.append((key, subprocess.Popen([
            chrome, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}", "--no-pdf-header-footer",
            "--virtual-time-budget=8000", f"--print-to-pdf={folder / (name + '.pdf')}", page.as_uri()],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
    for key, job in jobs:
        job.wait(timeout=60)
        print(key, (out / key / f"{name}.pdf").stat().st_size, "bytes")


def main(out):
    src = pathlib.Path(__file__).with_name("privacy_src.html").read_text(encoding="utf-8")
    texts = {}
    for key, (brand, site, email) in BRANDS.items():
        others = [b[0] for k, b in BRANDS.items() if k != key]
        texts[key] = (src.replace("{{BRAND}}", brand).replace("{{SITE}}", site).replace("{{EMAIL}}", email)
                      .replace("{{SISTERS}}", ", ".join(others[:-1]) + " and " + others[-1]))
        assert "{{" not in texts[key], key
    print_all(out, "privacy", texts)


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]).resolve())
