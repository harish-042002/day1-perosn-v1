"""minifish - a small MiroFish-style swarm A/B test for two image sets.

Pipeline (see cli.cmd_run for the exact order):
    llm.py          codex exec wrapper (JSON schema out, images in) + a mock backend
    personas.py     segments -> exact segment/gender slots -> personas -> follow graph
    stages.py       read images -> first poll -> feed rounds (World) -> final poll
    report.py       every statistic and the verdict rule (pure Python, no model)
    html_report.py  one self-contained report.html per run

Start with CLAUDE.md if you are an AI assistant setting this up for someone.
"""
