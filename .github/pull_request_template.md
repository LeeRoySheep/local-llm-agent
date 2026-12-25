<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
## Summary

-

## Test plan

- [ ] `make check`
- [ ] macOS app bundle checked when packaging changed
- [ ] iOS Simulator build checked when iOS changed
- [ ] No secrets, runtime state, workflow traces, or workspace artifacts included

## Project constraints

- [ ] Preserves local-only operation with no ads, analytics, tracking, or paid gates
- [ ] Does not silently reintroduce default authentication or sandbox/confirmation walls
- [ ] Keeps backend dependencies within the Python standard library unless explicitly approved
