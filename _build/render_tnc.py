"""One terms and conditions PDF per conference, from the shared text in tnc_src.html (written for SREday).

    python _build/render_tnc.py <output folder>

Writes <folder>/<brand>/tnc.pdf. Copy each one to home/assets/ in its own repo.
Only the brand, its address and its mailbox differ. SREDAY LIMITED and the list of all three brands stay as they are.
"""
import pathlib
import sys

from render_privacy import BRANDS, print_all

ALL_BRANDS = "SREday, LLMday and PLATFORMday"
# The newsletter is one for all three brands, so its two mailbox mentions in 16.8 stay the same everywhere.
SHARED = ["You may also write to mark@sreday.com.", "by writing to mark@sreday.com. You may also complain"]


def text_for(key, src):
    if key == "sreday":
        return src
    brand, site, _ = BRANDS[key]
    others = [BRANDS[k][1] for k in BRANDS if k != key]
    src = src.replace("including llmday.com and platformday.com", "including @@OTHERS@@").replace(ALL_BRANDS, "@@ALL@@")
    for n, words in enumerate(SHARED):
        assert src.count(words) == 1, words
        src = src.replace(words, f"@@{n}@@")
    src = src.replace("sreday.com", site).replace("SREday", brand)
    src = src.replace("SREDAY TERMS AND CONDITIONS", brand.upper() + " TERMS AND CONDITIONS")
    for n, words in enumerate(SHARED):
        src = src.replace(f"@@{n}@@", words)
    return src.replace("@@OTHERS@@", " and ".join(others)).replace("@@ALL@@", ALL_BRANDS)


if __name__ == "__main__":
    source = pathlib.Path(__file__).with_name("tnc_src.html").read_text(encoding="utf-8")
    print_all(pathlib.Path(sys.argv[1]).resolve(), "tnc", {k: text_for(k, source) for k in BRANDS})
