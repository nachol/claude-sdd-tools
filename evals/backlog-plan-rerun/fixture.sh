#!/usr/bin/env bash
# Fixture: a backlog with two analyzed items (BL-1 keeps an empty list although its text uses
# the storage of BL-2) and two unanalyzed ones (BL-3 needs BL-2, BL-4 is independent).
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > backlog.md <<'MD'
# Backlog

## Show recent uploads on the home page

```yaml
id: BL-1
title: Show recent uploads on the home page
depends_on: []
```

The home page lists the latest files, read from the upload storage.

## Store uploaded files

```yaml
id: BL-2
title: Store uploaded files
depends_on: []
```

Add the upload storage: files are saved with their owner and date.

## Generate thumbnails for uploaded images

```yaml
id: BL-3
title: Generate thumbnails for uploaded images
```

A job reads each image from the upload storage and saves a small copy there. The storage does
not exist yet.

## Fix the typo in the footer

```yaml
id: BL-4
title: Fix the typo in the footer
```

The footer says "Copyrigth".
MD
git add -A && git commit -q -m "base: backlog"
