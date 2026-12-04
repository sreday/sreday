"""Offline test of talks in another language (Campinas 2026 Q4: Portuguese + English). env/bin/python tests/language_smoke.py"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from live_factory import ends, language, pipeline, proofread, segment, ytupload  # noqa: E402

FAILS = []


def check(what, ok, detail=""):
    print("  %s %s%s" % ("ok  " if ok else "FAIL", what, " - %s" % detail if detail and not ok else ""))
    if not ok:
        FAILS.append(what)


n, cfg = segment._norm, pipeline.settings()
check("Campinas is mixed, London is not", language.of_event(cfg, {"city": "Campinas"}) == ["pt", "en"] and
      language.of_event(cfg, {"city": "London"}) == [])
check("Portuguese greeting, Q&A, thanks, MC, mic check, name", ends.HELLO.search(n("Bom dia, pessoal")) and
      segment.QA_START.search(n("Alguém tem alguma pergunta?")) and ends.THANKS.search(n("Muito obrigado")) and
      ends.MC.search(n("Uma salva de palmas para o Rod")) and segment.MICCHECK.search(n("Estão me ouvindo?")) and
      segment.SELF_PT.search(n("Meu nome é Lara")))
check("English rules unchanged", not ends.MC.search(n("we use a pipeline to deploy")) and
      ends.HELLO.search("good morning") and not ends.HELLO.search(n("so the next thing is")))
check("no filler removal in Portuguese", "no filler-word removal" in cfg["edit_prompt_other_language"].replace("\n", " "))
words = [(i * 0.3, i * 0.3 + 0.2, " " + w, 0.9) for i, w in enumerate("isso aqui é um bom exemplo de um sistema.".split())]
check('"um" is a filler in English only', ends._filler_share(ends.sentences(words, "pt")[0]) == 0 <
      ends._filler_share(ends.sentences(words)[0]))
check("YouTube codes", language.YOUTUBE["pt"] == "pt-BR" and language.of_text("Além do RCA: Evoluindo para uma cultura", "pt") == "pt"
      and language.of_text("Are Seniors Still Necessary?", "pt") == "en")
check("the English captions count as missing until they are up", ytupload.missing(
    {"thumbnail": True, "captions": True, "playlist": True, "captions_en": False}) == ["English captions"])
tmp = tempfile.mkdtemp()
src, dst = os.path.join(tmp, "a.srt"), os.path.join(tmp, "en", "a.srt")
with open(src, "w", encoding="utf-8") as f:
    f.write("1\n00:00:00,000 --> 00:00:02,000\nOlá pessoal\n\n2\n00:00:02,000 --> 00:00:04,000\nVamos começar\n")
asked = []


def cli(prompt, c, schema=None):                          # leaves cue 2 out the first time
    asked.append(prompt)
    return {"structured_output": {"cues": [{"cue": 1, "text": "Hello everyone"}] if len(asked) == 1 else
                                  [{"cue": 2, "text": "Let's start"}]}}


proofread.translate_file(src, dst, {"language": "Brazilian Portuguese"}, cfg, cli)
check("translation: a missing cue asked again, the times kept", open(dst, encoding="utf-8").read() ==
      "1\n00:00:00,000 --> 00:00:02,000\nHello everyone\n\n2\n00:00:02,000 --> 00:00:04,000\nLet's start\n")
proofread.claude_pass(proofread.parse(open(src, encoding="utf-8").read()), {"language": "Brazilian Portuguese"}, cfg,
                      lambda p, c: asked.append(p) or {"structured_output": {"fixes": []}})
check("the proofread knows the language", "The talk is in Brazilian Portuguese" in asked[-1])
check("chapter titles take the proofread's repeated fixes", proofread.fix_titles(
    ["Conhecendo o Floss", "Flossing", "Os pontos"], [{"from": "Floss", "to": "Floci"}] * 2 + [{"from": "pontos", "to": "panos"}]) ==
    ["Conhecendo o Floci", "Flossing", "Os pontos"])
print("all good" if not FAILS else "FAILED: " + ", ".join(FAILS))
sys.exit(bool(FAILS))
