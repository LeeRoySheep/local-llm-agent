# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
.PHONY: run test check app dmg clean

run:
	python3 app.py

test:
	python3 -m unittest discover -s tests -v

check: test
	python3 -m py_compile app.py
	node --check static/app.js

app:
	./scripts/build_mac_app.sh

dmg:
	./scripts/build_dmg.sh

clean:
	rm -rf build dist __pycache__ tests/__pycache__
