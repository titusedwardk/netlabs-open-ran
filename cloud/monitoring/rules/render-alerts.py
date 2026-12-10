#!/usr/bin/env python3
"""Render the station release pin at deploy time, keeping bootstrap.sh authoritative."""
import os
import sys
import pathlib
import re

REPO = pathlib.Path(__file__).resolve().parents[3]


def render(template, bootstrap):
    pins = re.findall(r'\bOAI_RELEASE=(oai-build-[A-Za-z0-9._-]+)', bootstrap)
    if len(pins) != 1:
        raise ValueError("expected exactly one OAI_RELEASE pin in bootstrap.sh")
    if "__OAI_RELEASE__" not in template:
        raise ValueError("release placeholder missing from alerts template")
    return template.replace("__OAI_RELEASE__", pins[0])


if __name__ == "__main__":
    text = render((REPO / "cloud/monitoring/rules/alerts.yml").read_text(),
                 (REPO / "ran/site/bootstrap.sh").read_text())
    if os.environ.get("PLACEMENT", "cloud") == "campus":
        sys.path.insert(0, str(REPO/"cloud/monitoring"))
        from campus import alerts
        text = alerts(text)
    print(text, end="")
