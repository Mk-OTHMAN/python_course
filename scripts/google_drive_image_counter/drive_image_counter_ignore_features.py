from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


# ============================================================
# CONFIGURATION
# ============================================================

SCOPES = [
    "https://www.googleapis.com/auth/drive.metadata.readonly"
]

FOLDER_MIME_TYPE = "application/vnd.google-apps.folder"

PAGE_SIZE = 1000

DEFAULT_CREDENTIALS = "credentials.json"
DEFAULT_TOKEN = "token.json"
DEFAULT_REPORT_DIR = "reports"


# ============================================================
# DIRECTORIES TO IGNORE
# ============================================================

IGNORED_DIRECTORIES = {
    "blurry",
    "low_light",
    "low_resolution",
    "overexposed",
    "noise",
    "compression",
    "Multiple",
    "Fake",
}

# Case-insensitive lookup set, so "Blurry", "BLURRY", "blurry" etc. are all
# ignored the same way, regardless of how the folder is actually capitalized
# on Google Drive.
_IGNORED_DIRECTORIES_LOWER = {name.lower() for name in IGNORED_DIRECTORIES}


# ============================================================
# GOOGLE AUTHENTICATION
# ============================================================

def authenticate(
    credentials_file: str,
    token_file: str
):
    """
    Authenticate with Google Drive using
    read-only metadata access.
    """

    credentials = None

    # --------------------------------------------------------
    # Load existing token
    # --------------------------------------------------------

    if os.path.exists(token_file):

        credentials = (
            Credentials.from_authorized_user_file(
                token_file,
                SCOPES
            )
        )

    # --------------------------------------------------------
    # Refresh expired token
    # --------------------------------------------------------

    if (
        credentials
        and credentials.expired
        and credentials.refresh_token
    ):

        print(
            "Refreshing Google authentication..."
        )

        credentials.refresh(
            Request()
        )

    # --------------------------------------------------------
    # First authentication
    # --------------------------------------------------------

    elif not credentials or not credentials.valid:

        if not os.path.exists(
            credentials_file
        ):

            raise FileNotFoundError(
                f"Credentials file not found: "
                f"{credentials_file}"
            )

        print(
            "Starting Google authentication..."
        )

        flow = (
            InstalledAppFlow
            .from_client_secrets_file(
                credentials_file,
                SCOPES
            )
        )

        credentials = (
            flow.run_local_server(
                port=0,
                open_browser=True
            )
        )

        # ----------------------------------------------------
        # Save token
        # ----------------------------------------------------

        with open(
            token_file,
            "w",
            encoding="utf-8"
        ) as file:

            file.write(
                credentials.to_json()
            )

    # --------------------------------------------------------
    # Build Google Drive service
    # --------------------------------------------------------

    service = build(
        "drive",
        "v3",
        credentials=credentials
    )

    return service


# ============================================================
# GET FOLDER INFORMATION
# ============================================================

def get_folder(
    service,
    folder_id: str
):
    """
    Get information about the selected root folder.
    """

    return (
        service.files()
        .get(
            fileId=folder_id,

            fields=(
                "id,"
                "name,"
                "mimeType,"
                "driveId"
            ),

            supportsAllDrives=True
        )
        .execute()
    )


# ============================================================
# LIST FOLDER CONTENTS
# ============================================================

def list_children(
    service,
    folder_id: str
):
    """
    Get all files and folders directly
    inside the specified folder.

    Handles pagination and shared drives.
    """

    files = []

    page_token = None

    query = (
        f"'{folder_id}' in parents "
        "and trashed = false"
    )

    while True:

        response = (
            service.files()
            .list(

                q=query,

                pageSize=PAGE_SIZE,

                pageToken=page_token,

                fields=(
                    "nextPageToken,"
                    "files("
                    "id,"
                    "name,"
                    "mimeType,"
                    "fileExtension,"
                    "size"
                    ")"
                ),

                spaces="drive",

                includeItemsFromAllDrives=True,

                supportsAllDrives=True
            )
            .execute()
        )

        files.extend(
            response.get(
                "files",
                []
            )
        )

        page_token = response.get(
            "nextPageToken"
        )

        if not page_token:
            break

    return files


# ============================================================
# DRIVE SCANNER
# ============================================================

class DriveScanner:

    def __init__(
        self,
        service
    ):

        self.service = service

        # ----------------------------------------------------
        # Folder tracking
        # ----------------------------------------------------

        self.visited_folders = set()

        self.folders = {}

        # ----------------------------------------------------
        # Image tracking
        # ----------------------------------------------------

        self.image_ids = set()

        self.images = {}

        # ----------------------------------------------------
        # Folder counters
        # ----------------------------------------------------

        self.direct_images = Counter()

        self.recursive_images = Counter()

        # ----------------------------------------------------
        # Global counters
        # ----------------------------------------------------

        self.total_files = 0

        self.total_folders = 0

        self.total_images = 0

        # ----------------------------------------------------
        # Image information
        # ----------------------------------------------------

        self.extensions = Counter()

        self.mime_types = Counter()

        # ----------------------------------------------------
        # Ignored folders counter
        # ----------------------------------------------------

        self.ignored_folders = Counter()

    # ========================================================
    # SCAN FOLDER
    # ========================================================

    def scan(
        self,
        folder_id: str,
        folder_path: str,
        depth: int = 0
    ):
        """
        Recursively scan a folder.

        Ignored directories are completely skipped.
        """

        # ----------------------------------------------------
        # Prevent duplicate scans
        # ----------------------------------------------------

        if folder_id in self.visited_folders:

            return 0

        self.visited_folders.add(
            folder_id
        )

        self.total_folders += 1

        # ----------------------------------------------------
        # Show progress
        # ----------------------------------------------------

        indent = "  " * depth

        print(
            f"{indent}📁 {folder_path}"
        )

        # ----------------------------------------------------
        # Get folder contents
        # ----------------------------------------------------

        children = list_children(
            self.service,
            folder_id
        )

        recursive_image_count = 0

        # ----------------------------------------------------
        # Process every item
        # ----------------------------------------------------

        for item in children:

            item_id = item[
                "id"
            ]

            item_name = item[
                "name"
            ]

            mime_type = item[
                "mimeType"
            ]

            # =================================================
            # SUBFOLDER
            # =================================================

            if mime_type == FOLDER_MIME_TYPE:

                # ------------------------------------------------
                # Ignore selected directories completely
                # ------------------------------------------------

                if item_name.lower() in _IGNORED_DIRECTORIES_LOWER:

                    self.ignored_folders[
                        item_name.lower()
                    ] += 1

                    print(
                        f"{'  ' * (depth + 1)}"
                        f"🚫 {item_name} (ignored)"
                    )

                    continue

                # ------------------------------------------------
                # Normal folder
                # ------------------------------------------------

                child_path = (
                    f"{folder_path}/"
                    f"{item_name}"
                )

                self.folders[
                    item_id
                ] = {

                    "id":
                        item_id,

                    "name":
                        item_name,

                    "path":
                        child_path
                }

                child_image_count = (
                    self.scan(
                        item_id,
                        child_path,
                        depth + 1
                    )
                )

                recursive_image_count += (
                    child_image_count
                )

            # =================================================
            # IMAGE
            # =================================================

            elif mime_type.startswith(
                "image/"
            ):

                self.total_files += 1

                recursive_image_count += 1

                self.direct_images[
                    folder_path
                ] += 1

                # ------------------------------------------------
                # Count unique images
                # ------------------------------------------------

                if item_id not in self.image_ids:

                    self.image_ids.add(
                        item_id
                    )

                    self.total_images += 1

                    extension = (
                        item.get(
                            "fileExtension",
                            ""
                        )
                        .lower()
                        .strip()
                    )

                    if extension:

                        self.extensions[
                            extension
                        ] += 1

                    self.mime_types[
                        mime_type
                    ] += 1

                    self.images[
                        item_id
                    ] = {

                        "id":
                            item_id,

                        "name":
                            item_name,

                        "mimeType":
                            mime_type,

                        "fileExtension":
                            extension,

                        "size":
                            item.get(
                                "size",
                                ""
                            ),

                        "folder":
                            folder_path
                    }

            # =================================================
            # OTHER FILE
            # =================================================

            else:

                self.total_files += 1

        # ----------------------------------------------------
        # Save recursive count
        # ----------------------------------------------------

        self.recursive_images[
            folder_path
        ] = recursive_image_count

        return recursive_image_count


# ============================================================
# BUILD REPORT
# ============================================================

def build_report(
    scanner: DriveScanner,
    root_folder: dict
):

    all_paths = set()

    all_paths.update(
        scanner.direct_images.keys()
    )

    all_paths.update(
        scanner.recursive_images.keys()
    )

    folders = {}

    for path in sorted(
        all_paths
    ):

        folders[path] = {

            "direct_images":
                scanner.direct_images[
                    path
                ],

            "recursive_images":
                scanner.recursive_images[
                    path
                ]
        }

    return {

        "root_folder": {

            "id":
                root_folder[
                    "id"
                ],

            "name":
                root_folder[
                    "name"
                ],

            "drive_id":
                root_folder.get(
                    "driveId"
                )
        },

        "summary": {

            "total_unique_images":
                scanner.total_images,

            "total_files":
                scanner.total_files,

            "total_folders":
                scanner.total_folders
        },

        "ignored_directories":
            sorted(
                IGNORED_DIRECTORIES
            ),

        "ignored_folder_counts":
            dict(
                scanner.ignored_folders
            ),

        "image_extensions":
            dict(
                scanner.extensions
            ),

        "mime_types":
            dict(
                scanner.mime_types
            ),

        "folders":
            folders,

        "images":
            list(
                scanner.images.values()
            )
    }


# ============================================================
# SAVE JSON REPORT
# ============================================================

def save_json(
    report: dict,
    output_path: Path
):

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=2,
            ensure_ascii=False
        )


# ============================================================
# SAVE CSV REPORT
# ============================================================

def save_csv(
    report: dict,
    output_path: Path
):

    fields = [

        "folder",

        "direct_images",

        "recursive_images"
    ]

    with open(
        output_path,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()

        for folder, data in report[
            "folders"
        ].items():

            writer.writerow({

                "folder":
                    folder,

                "direct_images":
                    data[
                        "direct_images"
                    ],

                "recursive_images":
                    data[
                        "recursive_images"
                    ]
            })


# ============================================================
# PRINT REPORT
# ============================================================

def print_report(
    report: dict
):

    root = report[
        "root_folder"
    ]

    summary = report[
        "summary"
    ]

    print()

    print("=" * 70)

    print(
        "GOOGLE DRIVE IMAGE REPORT"
    )

    print("=" * 70)

    print()

    print(
        f"Root folder:      "
        f"{root['name']}"
    )

    if root.get(
        "drive_id"
    ):

        print(
            f"Drive ID:         "
            f"{root['drive_id']}"
        )

    print()

    print(
        f"Total files:      "
        f"{summary['total_files']:,}"
    )

    print(
        f"Total folders:    "
        f"{summary['total_folders']:,}"
    )

    print()

    print(
        "Ignored directories:"
    )

    for directory in sorted(
        IGNORED_DIRECTORIES
    ):

        count = report[
            "ignored_folder_counts"
        ].get(
            directory.lower(),
            0
        )

        print(
            f"  🚫 {directory}"
            f" ({count} found)"
        )

    print()

    print(
        f"TOTAL IMAGES IS = "
        f"{summary['total_unique_images']:,}"
    )

    print()

    print("=" * 70)

    print()


# ============================================================
# MAIN
# ============================================================

def main():

    parser = argparse.ArgumentParser(

        description=(
            "Count images recursively "
            "inside a Google Drive folder "
            "while ignoring selected "
            "directories."
        )
    )

    parser.add_argument(

        "folder_id",

        help=(
            "Google Drive folder ID."
        )
    )

    parser.add_argument(

        "--credentials",

        default=DEFAULT_CREDENTIALS,

        help=(
            "Path to credentials.json."
        )
    )

    parser.add_argument(

        "--token",

        default=DEFAULT_TOKEN,

        help=(
            "Path to token.json."
        )
    )

    parser.add_argument(

        "--output-dir",

        default=DEFAULT_REPORT_DIR,

        help=(
            "Directory for reports."
        )
    )

    args = parser.parse_args()

    # ========================================================
    # AUTHENTICATION
    # ========================================================

    print()

    print(
        "Authenticating with Google Drive..."
    )

    try:

        service = authenticate(
            args.credentials,
            args.token
        )

    except Exception as error:

        print()

        print(
            "ERROR: Authentication failed."
        )

        print()

        print(error)

        sys.exit(1)

    # ========================================================
    # GET ROOT FOLDER
    # ========================================================

    try:

        root_folder = get_folder(
            service,
            args.folder_id
        )

    except HttpError as error:

        print()

        print(
            "ERROR: Could not access "
            "the Google Drive folder."
        )

        print()

        print(error)

        print()

        print(
            "Possible causes:"
        )

        print(
            "1. The folder ID is incorrect."
        )

        print(
            "2. The authenticated account "
            "does not have access."
        )

        print(
            "3. The company folder has "
            "restricted permissions."
        )

        print(
            "4. The folder belongs to a "
            "Shared Drive with restricted access."
        )

        sys.exit(1)

    # ========================================================
    # VERIFY FOLDER
    # ========================================================

    if (
        root_folder["mimeType"]
        != FOLDER_MIME_TYPE
    ):

        print()

        print(
            "ERROR: The supplied ID "
            "is not a folder."
        )

        sys.exit(1)

    # ========================================================
    # START SCAN
    # ========================================================

    print()

    print(
        f"Root folder: "
        f"{root_folder['name']}"
    )

    if root_folder.get(
        "driveId"
    ):

        print(
            "Location: Shared Drive"
        )

    else:

        print(
            "Location: Shared folder"
        )

    print()

    print(
        "Ignored directories:"
    )

    for directory in sorted(
        IGNORED_DIRECTORIES
    ):

        print(
            f"  🚫 {directory}"
        )

    print()

    print(
        "Starting recursive scan..."
    )

    print()

    scanner = DriveScanner(
        service
    )

    try:

        scanner.scan(

            root_folder[
                "id"
            ],

            root_folder[
                "name"
            ]
        )

    except HttpError as error:

        print()

        print(
            "ERROR: Scan failed."
        )

        print()

        print(error)

        sys.exit(1)

    # ========================================================
    # BUILD REPORT
    # ========================================================

    report = build_report(
        scanner,
        root_folder
    )

    # ========================================================
    # CREATE OUTPUT DIRECTORY
    # ========================================================

    output_dir = Path(
        args.output_dir
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    # ========================================================
    # REPORT FILES
    # ========================================================

    json_path = (
        output_dir
        / "image_count_report.json"
    )

    csv_path = (
        output_dir
        / "folder_image_counts.csv"
    )

    # ========================================================
    # SAVE REPORTS
    # ========================================================

    save_json(
        report,
        json_path
    )

    save_csv(
        report,
        csv_path
    )

    # ========================================================
    # PRINT FINAL RESULT
    # ========================================================

    print_report(
        report
    )

    # ========================================================
    # FINAL COUNT
    # ========================================================

    total_images = report[
        "summary"
    ][
        "total_unique_images"
    ]

    print(
        f"TOTAL IMAGES IS = "
        f"{total_images:,}"
    )

    print()

    print(
        f"JSON report: "
        f"{json_path}"
    )

    print(
        f"CSV report:  "
        f"{csv_path}"
    )

    print()


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()