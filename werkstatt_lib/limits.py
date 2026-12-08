# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""One size policy for uploads, archives, and transfers.

These limits used to live wherever they were first needed, and they
contradicted each other: an upload could be larger than a backup member is
allowed to be, so Werkstatt accepted a file and then failed every later backup
of that project. Keeping the numbers in one place makes the relationship
between them a property of the product rather than a coincidence.

The rule that ties them together: whatever Werkstatt accepts into a project
must still fit into a backup of that project, and every backup Werkstatt
writes must be restorable through at least one route offered in the interface.
Archives larger than the transfer limit are restored from the backups folder
instead of being uploaded again.
"""

from __future__ import annotations


MIB = 1024 * 1024
GIB = 1024 * MIB

# The largest single file a project may hold, and therefore also the largest
# member a backup of it may contain. The two are the same number on purpose.
MAX_PROJECT_FILE_BYTES = 500 * MIB
MAX_ARCHIVE_MEMBER_BYTES = MAX_PROJECT_FILE_BYTES
MAX_ARCHIVE_TEXT_MEMBER_BYTES = 16 * MIB
MAX_ARCHIVE_TOTAL_UNPACKED_BYTES = 4 * GIB
MAX_ARCHIVE_MEMBERS = 50000

# HTTP transfer ceilings. A media upload can never exceed one project file, and
# an archive dragged in from outside stays at a size a browser transfer and its
# temporary copy handle comfortably; anything larger goes through the backups
# folder, which needs no transfer at all.
MAX_MEDIA_UPLOAD_BODY_BYTES = MAX_PROJECT_FILE_BYTES
MAX_ARCHIVE_UPLOAD_BODY_BYTES = 512 * MIB
