"""Offline test of sitetext.py: SRT -> paragraphs, and the release gate (2026-12-12). python tests/sitetext_smoke.py"""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from live_factory import sitetext  # noqa: E402

SRT = "\n\n".join("%d\n00:%02d:%02d,000 --> 00:%02d:%02d,500\n%s" % (
    i + 1, (i * 7) // 60, (i * 7) % 60, (i * 7 + 6) // 60, (i * 7 + 6) % 60,
    "Sentence %d ends here." % i if i % 3 == 2 else "words of cue %d and" % i) for i in range(40))
SRT += "\n\n41\n00:04:40,000 --> 00:04:44,000\nwrite to me at someone@example.com please.\n"

paras = sitetext.paragraphs(SRT)
assert len(sitetext.cues(SRT)) == 41, len(sitetext.cues(SRT))
assert 3 <= len(paras) <= 8, paras
assert paras[0][0] == 0 and all(b[0] > a[0] for a, b in zip(paras, paras[1:]))
assert all(b[0] - a[0] <= sitetext.PARA_MAX + 7 for a, b in zip(paras, paras[1:])), "a paragraph ran too long"
assert "someone@example.com" not in " ".join(p for _, p in paras) and "[address]" in paras[-1][1]
f = sitetext.as_file(SRT, "abcdefghijk", "A talk", "es")
assert f.startswith("# A talk\n") and "# lang: es" in f and "\n0\t" in f

now = datetime.datetime(2026, 12, 31, 12, 0, tzinfo=datetime.timezone.utc)
up = {"id": "x", "upload_status": "uploaded", "privacy": "private"}
assert not sitetext.is_public(dict(up, publish_at="2026-12-31T11:30:00Z"), now)      # inside the hour's margin
assert sitetext.is_public(dict(up, publish_at="2026-12-31T09:00:00Z"), now)
assert not sitetext.is_public(dict(up, publish_at="2027-01-09T09:00:00Z"), now)
assert not sitetext.is_public(dict(up, publish_at=""), now)
assert sitetext.is_public(dict(up, privacy="public"), now)
assert not sitetext.is_public({"id": "x", "upload_status": "failed", "privacy": "public"}, now)
assert not sitetext.is_public({"privacy": "public"}, now)
print("sitetext smoke: ok (%d paragraphs)" % len(paras))
