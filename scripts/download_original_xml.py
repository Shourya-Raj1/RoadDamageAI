from pathlib import Path, PurePosixPath
import io
import zipfile
import requests
import time
import struct
import random

ROOT = Path(__file__).resolve().parents[1]

URL = "https://ndownloader.figshare.com/files/38030910"

OUTPUT = ROOT / "datasets" / "original_annotations"
DATASET = ROOT / "datasets" / "RDD_SPLIT"

COUNTRY = "Japan"
TARGET_CLASS = 1
MAX_FILES = 100

OUTPUT.mkdir(parents=True, exist_ok=True)

random.seed(42)


# ==========================================
# REMOTE HTTP RANGE READER
# ==========================================

class HTTPRangeReader(io.RawIOBase):

    def __init__(self, url):

        self.url = url
        self.position = 0
        self.session = requests.Session()
        self.downloaded_bytes = 0

        with self.session.get(
            self.url,
            headers={"Range": "bytes=0-0"},
            stream=True,
            timeout=60
        ) as response:

            if response.status_code != 206:
                raise RuntimeError(
                    "Partial download not supported"
                )

            self.size = int(
                response.headers["Content-Range"]
                .split("/")[-1]
            )

        print("Archive size:", self.size, "bytes")

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):

        if whence == 0:
            position = offset

        elif whence == 1:
            position = self.position + offset

        elif whence == 2:
            position = self.size + offset

        else:
            raise ValueError("Invalid seek mode")

        if position < 0:
            raise ValueError("Invalid position")

        self.position = position

        return self.position

    def read(self, size=-1):

        if self.position >= self.size:
            return b""

        if size is None or size < 0:
            size = self.size - self.position

        size = min(
            size,
            self.size - self.position
        )

        if size <= 0:
            return b""

        # Prevent accidental large downloads
        if size > 100 * 1024 * 1024:
            raise RuntimeError(
                "Requested range exceeds safety limit"
            )

        start = self.position
        end = start + size - 1

        for attempt in range(3):

            try:

                with self.session.get(
                    self.url,
                    headers={
                        "Range": f"bytes={start}-{end}",
                        "Accept-Encoding": "identity"
                    },
                    stream=True,
                    timeout=90
                ) as response:

                    if response.status_code != 206:
                        raise RuntimeError(
                            f"HTTP {response.status_code}"
                        )

                    expected = (
                        f"bytes {start}-{end}/{self.size}"
                    )

                    actual = response.headers.get(
                        "Content-Range", ""
                    )

                    if actual != expected:
                        raise RuntimeError(
                            "Unexpected Content-Range"
                        )

                    data = response.content

                    if len(data) != size:
                        raise RuntimeError(
                            "Incomplete response"
                        )

                    self.position += len(data)
                    self.downloaded_bytes += len(data)

                    return data

            except Exception as error:

                print(
                    f"Range request retry "
                    f"{attempt + 1}/3: {error}"
                )

                if attempt == 2:
                    raise

                time.sleep(2)

    def close(self):

        self.session.close()
        super().close()


# ==========================================
# NESTED ZIP READER
# ==========================================

class NestedZipReader(io.RawIOBase):

    def __init__(self, parent, start, size):

        self.parent = parent
        self.start = start
        self.size = size
        self.position = 0

        # Cache nearby bytes
        self.cache_start = -1
        self.cache = b""
        self.block_size = 65536

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):

        if whence == 0:
            position = offset

        elif whence == 1:
            position = self.position + offset

        elif whence == 2:
            position = self.size + offset

        else:
            raise ValueError("Invalid seek mode")

        if position < 0:
            raise ValueError("Invalid position")

        self.position = position

        return self.position

    def read(self, size=-1):

        if self.position >= self.size:
            return b""

        if size is None or size < 0:
            size = self.size - self.position

        size = min(
            size,
            self.size - self.position
        )

        if size <= 0:
            return b""

        start = self.position
        end = start + size

        cache_end = (
            self.cache_start + len(self.cache)
        )

        if (
            self.cache_start <= start
            and end <= cache_end
        ):

            relative = start - self.cache_start

            data = self.cache[
                relative:relative + size
            ]

        else:

            fetch_size = min(
                max(size, self.block_size),
                self.size - start
            )

            self.parent.seek(
                self.start + start
            )

            self.cache = self.parent.read(
                fetch_size
            )

            self.cache_start = start

            data = self.cache[:size]

        self.position += len(data)

        return data


# ==========================================
# FIND NESTED ZIP DATA OFFSET
# ==========================================

def get_data_offset(reader, info):

    reader.seek(info.header_offset)

    header = reader.read(30)

    fields = struct.unpack(
        "<4s5H3I2H",
        header
    )

    signature = fields[0]

    if signature != b"PK\x03\x04":

        raise RuntimeError(
            "Invalid ZIP local header"
        )

    filename_length = fields[-2]
    extra_length = fields[-1]

    return (
        info.header_offset
        + 30
        + filename_length
        + extra_length
    )


# ==========================================
# FIND JAPAN IMAGES CONTAINING CLASS_1
# ==========================================

def existing_label_names():

    names = set()

    print("\n===== TARGETED CLASS SEARCH =====")

    for split in ["train", "val", "test"]:

        directory = DATASET / split / "labels"

        split_count = 0

        for path in directory.glob(
            f"{COUNTRY}_*.txt"
        ):

            for line in path.read_text().splitlines():

                values = line.split()

                if len(values) != 5:
                    continue

                try:

                    class_id = float(values[0])

                    if class_id == TARGET_CLASS:

                        names.add(
                            path.stem.lower()
                        )

                        split_count += 1
                        break

                except ValueError:

                    continue

        print(
            f"{split}: {split_count} images "
            f"containing Class_{TARGET_CLASS}"
        )

    return names


# ==========================================
# MAIN EXTRACTION PROCESS
# ==========================================

def main():

    print(
        "===== TARGETED JAPAN XML EXTRACTION ====="
    )

    print("Country:", COUNTRY)
    print("Target class:", TARGET_CLASS)
    print("Maximum XML files:", MAX_FILES)

    local_labels = existing_label_names()

    print(
        "\nTotal matching local YOLO labels:",
        len(local_labels)
    )

    if not local_labels:

        print("No suitable local labels found.")
        return

    print("\nConnecting to Figshare...")

    with HTTPRangeReader(URL) as reader:

        with zipfile.ZipFile(reader) as outer:

            country_entries = [

                info for info in outer.infolist()

                if PurePosixPath(
                    info.filename
                ).name.lower()
                == f"{COUNTRY.lower()}.zip"

            ]

            if len(country_entries) != 1:

                raise RuntimeError(
                    "Country archive not uniquely found"
                )

            info = country_entries[0]

            print(
                "\nCountry archive:",
                info.filename
            )

            print(
                "Country archive size:",
                round(info.file_size / 1024**2, 2),
                "MB"
            )

            if info.compress_type != zipfile.ZIP_STORED:

                raise RuntimeError(
                    "Nested archive is not STORED"
                )

            if info.flag_bits & 1:

                raise RuntimeError(
                    "Nested archive is encrypted"
                )

            data_offset = get_data_offset(
                reader, info
            )

            print(
                "Nested ZIP data offset:",
                data_offset
            )

            with NestedZipReader(
                reader,
                data_offset,
                info.file_size
            ) as nested_reader:

                with zipfile.ZipFile(
                    nested_reader
                ) as inner:

                    print(
                        "Nested archive entries:",
                        len(inner.infolist())
                    )

                    xml_files = [

                        entry for entry
                        in inner.infolist()

                        if entry.filename
                        .lower().endswith(".xml")

                    ]

                    print(
                        "Original Japan XML files:",
                        len(xml_files)
                    )

                    matching_files = [

                        entry for entry in xml_files

                        if PurePosixPath(
                            entry.filename
                        ).stem.lower()
                        in local_labels

                    ]

                    print(
                        "XML files containing target class:",
                        len(matching_files)
                    )

                    if not matching_files:

                        print(
                            "No matching XML filenames."
                        )

                        return

                    selected = random.sample(

                        sorted(
                            matching_files,
                            key=lambda x: x.filename
                        ),

                        min(
                            MAX_FILES,
                            len(matching_files)
                        )

                    )

                    # Sort by archive offset to reduce seeks
                    selected.sort(
                        key=lambda x: x.header_offset
                    )

                    destination = OUTPUT / COUNTRY

                    destination.mkdir(
                        parents=True,
                        exist_ok=True
                    )

                    downloaded = 0
                    skipped = 0
                    failed = 0

                    for index, entry in enumerate(
                        selected, 1
                    ):

                        filename = PurePosixPath(
                            entry.filename
                        ).name

                        target = destination / filename

                        if (
                            target.exists()
                            and target.stat().st_size > 0
                        ):

                            skipped += 1

                            print(
                                f"[{index}/{len(selected)}] "
                                f"Already available: {filename}"
                            )

                            continue

                        try:

                            content = inner.read(entry)

                            # Write temporary file first
                            temporary = target.with_suffix(
                                ".xml.tmp"
                            )

                            temporary.write_bytes(content)

                            temporary.replace(target)

                            downloaded += 1

                            print(
                                f"[{index}/{len(selected)}] "
                                f"Downloaded: {filename}"
                            )

                        except Exception as error:

                            failed += 1

                            print(
                                "Extraction failed:",
                                filename,
                                error
                            )

                    print(
                        "\n===== EXTRACTION SUMMARY ====="
                    )

                    print("Country:", COUNTRY)

                    print(
                        "Target class:",
                        TARGET_CLASS
                    )

                    print(
                        "New XML files:",
                        downloaded
                    )

                    print(
                        "Existing files skipped:",
                        skipped
                    )

                    print(
                        "Failed extractions:",
                        failed
                    )

                    print(
                        "Available Japan XML files:",
                        len(list(
                            destination.glob("*.xml")
                        ))
                    )

                    print(
                        "Saved to:",
                        destination
                    )

        print(
            "\nRemote payload downloaded:",
            round(
                reader.downloaded_bytes / 1024**2,
                3
            ),
            "MB"
        )

    print(
        "Total original XML files:",
        len(list(OUTPUT.rglob("*.xml")))
    )

    print(
        "\n===== EXTRACTION FINISHED ====="
    )


if __name__ == "__main__":
    main()