#!/usr/bin/env bash
# Fixture: a roadmap and no backlog. Saved searches and email alerts both need the accounts of
# the first entry; the image build only has a priority wish, which is not a dependency.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > roadmap.md <<'MD'
# Roadmap

## Accounts and sign-in

People create an account with an email address and a password, and sign in to it.

## Saved searches per account

Each account keeps its own list of saved searches and can run them again.

## Email alerts for account activity

An email is sent to the account's address after a sign-in from a new device.

## Faster image build

The container image takes twelve minutes to build. We want this after the alerts, as a matter
of priority.
MD
git add -A && git commit -q -m "base: roadmap"
