#!/usr/bin/env python3
"""Validate Lightelligence unified plugin marketplace manifests."""

from __future__ import annotations

import sys

from lightelligence_marketplace import main

if __name__ == "__main__":
    raise SystemExit(main(["validate"]))
