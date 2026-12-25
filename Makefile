# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
.PHONY: run test check app dmg ios ios-zip ios-sim install install-system clean

run:
	python3 app.py

test:
	python3 -m unittest discover -s tests -v

check: test
	python3 -m py_compile app.py
	node --check static/app.js
	bash -n scripts/build_mac_app.sh
	bash -n scripts/build_dmg.sh
	bash -n scripts/install_mac_app.sh
	bash -n scripts/build_ios_app.sh
	bash -n scripts/package_ios_simulator.sh
	bash -n scripts/run_ios_simulator.sh
	swiftc -O -o /tmp/local-llm-agent-test macos/main.swift

app:
	./scripts/build_mac_app.sh

dmg:
	./scripts/build_dmg.sh

ios:
	./scripts/build_ios_app.sh

ios-zip:
	./scripts/package_ios_simulator.sh

ios-sim:
	./scripts/run_ios_simulator.sh

install:
	./scripts/install_mac_app.sh --user

install-system:
	./scripts/install_mac_app.sh --system

clean:
	rm -rf build dist __pycache__ tests/__pycache__
