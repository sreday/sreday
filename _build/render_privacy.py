"""One privacy policy per conference, from the shared text in privacy_src.html.

    python _build/render_privacy.py <output folder>

Writes <folder>/<brand>/privacy.pdf. Copy each one to home/assets/ in its own repo
(PEC: also portal/assets/). Every brand names only itself, plus one line saying which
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
    "pec": ("Prompt Engineering Conference", "promptengineering.rocks", "mark@sreday.com"),
}
CHROMES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def main(out):
    chrome = next(c for c in CHROMES if pathlib.Path(c).exists())
    src = pathlib.Path(__file__).with_name("privacy_src.html").read_text(encoding="utf-8")
    jobs = []
    for key, (brand, site, email) in BRANDS.items():
        others = [b[0] for k, b in BRANDS.items() if k != key]
        html = (src.replace("{{BRAND}}", brand).replace("{{SITE}}", site).replace("{{EMAIL}}", email)
                .replace("{{SISTERS}}", ", ".join(others[:-1]) + " and " + others[-1]))
        assert "{{" not in html, key
        folder = out / key
        folder.mkdir(parents=True, exist_ok=True)
        page = folder / "privacy.html"
        page.write_text(html, encoding="utf-8")
        profile = tempfile.mkdtemp(prefix="privacy-")
        jobs.append((key, subprocess.Popen([
            chrome, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}", "--no-pdf-header-footer",
            "--virtual-time-budget=8000", f"--print-to-pdf={folder / 'privacy.pdf'}", page.as_uri()],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
    for key, job in jobs:
        job.wait(timeout=60)
        print(key, (out / key / "privacy.pdf").stat().st_size, "bytes")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]).resolve())
