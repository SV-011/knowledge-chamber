"""Content recognition and wrapper dissolution for the KV.

A file that comes into a KV is read for what it actually is, from
its content - never from the name it arrived under, and never from
a label an OS or another app attached to it. The recognition is
made evident to the member in plain words; a file is never handed
back as garbled symbols because a surface trusted a name instead
of reading the bytes.

Wrappers an OS generates around content - an archive around a
single file, a base64 encoding around a binary - are dissolved at
ingress: what stands in the record is the content itself, with
the dissolution receipted alongside it.

Where the content's kind is evident and the file arrived under a
name or a form that does not match it, a faithful rebuild can be
offered: the same content under its appropriate extension, or
text re-encoded plainly. The rebuild is the member's act to take;
the original stands untouched either way.

Everything here is a pure function of the bytes presented. There
is no state, no counter, and nothing polls: recognition happens
in the act of bringing a file in, and is read back from the
receipts the act leaves.
"""

import base64
import binascii
import io
import json
import zipfile

_FORMAT_EXTS = {
    "PDF": {"pdf"},
    "PNG": {"png"},
    "JPEG": {"jpg", "jpeg"},
    "GIF": {"gif"},
    "WEBP": {"webp"},
    "HEIC": {"heic", "heif"},
    "MP3": {"mp3"},
    "WAV": {"wav"},
    "FLAC": {"flac"},
    "OGG": {"ogg"},
    "M4A": {"m4a"},
    "MP4": {"mp4", "m4v"},
    "MOV": {"mov"},
    "VCARD": {"vcf"},
    "ZIP": {"zip"},
    "TEXT": {"txt", "md", "csv", "log", "text"},
    "JSON": {"json"},
}

_CANONICAL_EXT = {
    "PDF": "pdf", "PNG": "png", "JPEG": "jpg", "GIF": "gif",
    "WEBP": "webp", "HEIC": "heic", "MP3": "mp3", "WAV": "wav",
    "FLAC": "flac", "OGG": "ogg", "M4A": "m4a", "MP4": "mp4",
    "MOV": "mov", "VCARD": "vcf", "ZIP": "zip", "TEXT": "txt",
    "JSON": "json",
}

_KIND_BY_FORMAT = {
    "PDF": "document",
    "PNG": "photo", "JPEG": "photo", "GIF": "photo",
    "WEBP": "photo", "HEIC": "photo",
    "MP3": "audio", "WAV": "audio", "FLAC": "audio",
    "OGG": "audio", "M4A": "audio",
    "MP4": "video", "MOV": "video",
    "VCARD": "contact",
    "ZIP": "archive",
    "TEXT": "document", "JSON": "document",
}

_EVIDENT = {
    "PDF": "a PDF document",
    "PNG": "a photo (PNG image)",
    "JPEG": "a photo (JPEG image)",
    "GIF": "an image (GIF)",
    "WEBP": "a photo (WebP image)",
    "HEIC": "a photo (HEIC image)",
    "MP3": "a song (MP3 audio)",
    "WAV": "an audio recording (WAV)",
    "FLAC": "an audio recording (FLAC)",
    "OGG": "an audio recording (OGG)",
    "M4A": "an audio recording (M4A)",
    "MP4": "a video (MP4)",
    "MOV": "a video (MOV)",
    "VCARD": "a contact card",
    "ZIP": "an archive (ZIP)",
    "TEXT": "plain text",
    "JSON": "structured text (JSON)",
    "DATA": "a file whose kind is not evident from its content",
}

_BINARY_FORMATS = {"PDF", "PNG", "JPEG", "GIF", "WEBP", "HEIC",
                   "MP3", "WAV", "FLAC", "OGG", "M4A", "MP4", "MOV",
                   "ZIP"}


def _extension(filename):
    if not filename or "." not in filename:
        return None
    ext = filename.rsplit(".", 1)[-1].strip().lower()
    return ext or None


def _decode_text(data):
    """(text, encoding) if the bytes are text, else (None, None).

    Binary is never called text: a NUL in the sample, or bytes no
    text encoding reads, means the content is not text and must
    never be rendered as symbols."""
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        try:
            return data.decode("utf-16"), "utf-16"
        except UnicodeDecodeError:
            return None, None
    if data.startswith(b"\xef\xbb\xbf"):
        try:
            return data.decode("utf-8-sig"), "utf-8"
        except UnicodeDecodeError:
            return None, None
    sample = data[:65536]
    if b"\x00" in sample:
        return None, None
    try:
        sample.decode("utf-8")
    except UnicodeDecodeError:
        try:
            sample[:-4].decode("utf-8")
        except UnicodeDecodeError:
            return None, None
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return sample.decode("utf-8", errors="ignore"), "utf-8"


def _ftyp_format(data):
    if len(data) < 12 or data[4:8] != b"ftyp":
        return None
    brand = data[8:12].decode("ascii", errors="ignore")
    if brand.strip() in ("heic", "heix", "mif1", "msf1", "heim"):
        return "HEIC"
    if brand == "M4A ":
        return "M4A"
    if brand == "qt  ":
        return "MOV"
    return "MP4"


def _magic_format(data):
    if data.startswith(b"%PDF-"):
        return "PDF"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "GIF"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "WEBP"
    if data.startswith(b"RIFF") and data[8:12] == b"WAVE":
        return "WAV"
    if data.startswith(b"fLaC"):
        return "FLAC"
    if data.startswith(b"OggS"):
        return "OGG"
    if data.startswith(b"ID3") or data.startswith(b"\xff\xfb"):
        return "MP3"
    if data.startswith(b"PK\x03\x04"):
        return "ZIP"
    return _ftyp_format(data)


def recognize(data, filename=None):
    """What this content is, read from the content itself.

    Returns kind (which of the member's apps the file belongs
    with), format, a plain-words evident label, the extension the
    file arrived under, whether that extension agrees with the
    content, and the text encoding when the content is text."""
    fmt = _magic_format(data)
    encoding = None
    if fmt is None:
        text, encoding = _decode_text(data)
        if text is not None:
            stripped = text.lstrip("\ufeff \t\r\n")
            if stripped.upper().startswith("BEGIN:VCARD"):
                fmt = "VCARD"
            elif stripped[:1] in ("{", "["):
                try:
                    json.loads(text)
                    fmt = "JSON"
                except (ValueError, UnicodeDecodeError):
                    fmt = "TEXT"
            else:
                fmt = "TEXT"
        else:
            fmt = "DATA"
            encoding = None
    ext = _extension(filename)
    agrees = None
    if fmt in _FORMAT_EXTS:
        agrees = ext in _FORMAT_EXTS[fmt] if ext else False
    return {
        "kind": _KIND_BY_FORMAT.get(fmt, "data"),
        "format": fmt,
        "evident": _EVIDENT[fmt],
        "extension": ext,
        "extension_agrees": agrees,
        "encoding": encoding,
    }


def dissolve(data, filename=None):
    """Dissolve an OS-generated wrapper, if the content wears one.

    A ZIP archive holding exactly one file is packaging around
    that file; a base64 text blob whose decoded bytes are a known
    binary kind is an encoding around that file. Both dissolve to
    the content itself. Anything else stands as presented. The
    returned recognition always describes the final bytes."""
    dissolved = None
    name = filename
    out = data
    if _magic_format(data) == "ZIP":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                members = [i for i in z.infolist() if not i.is_dir()]
                if len(members) == 1:
                    out = z.read(members[0].filename)
                    name = members[0].filename.split("/")[-1]
                    dissolved = "a ZIP archive wrapper"
        except zipfile.BadZipFile:
            pass
    if dissolved is None:
        try:
            compact = b"".join(data.split())
            if len(compact) >= 16 and len(compact) % 4 == 0:
                decoded = base64.b64decode(compact, validate=True)
                if _magic_format(decoded) in _BINARY_FORMATS:
                    out = decoded
                    dissolved = "a base64 wrapper"
        except (binascii.Error, ValueError):
            pass
    return {"data": out, "filename": name, "dissolved": dissolved,
            "recognition": recognize(out, name)}


def rebuild_offer(recognition, filename=None):
    """A plain-words offer to rebuild the file in its appropriate
    form, when a faithful rebuild exists - or None."""
    fmt = recognition["format"]
    if recognition.get("encoding") == "utf-16":
        return ("Its content is text in an older encoding. "
                "It can be rebuilt as plain UTF-8 text.")
    if fmt in _CANONICAL_EXT and recognition.get(
            "extension_agrees") is False:
        return (f"Its content is {recognition['evident']}. "
                f"It can be rebuilt as a .{_CANONICAL_EXT[fmt]} file.")
    return None


def apply_rebuild(data, filename, recognition):
    """Perform a faithful rebuild: (new_bytes, new_filename), or
    None when no faithful rebuild exists. The content does not
    change; only the form it stands in does."""
    fmt = recognition["format"]
    if recognition.get("encoding") == "utf-16":
        try:
            text = data.decode("utf-16")
        except UnicodeDecodeError:
            return None
        base = (filename or "file").rsplit(".", 1)[0]
        return text.encode("utf-8"), f"{base}.txt"
    if fmt in _CANONICAL_EXT and recognition.get(
            "extension_agrees") is False:
        base = (filename or "file").rsplit(".", 1)[0] \
            if filename and "." in filename else (filename or "file")
        return data, f"{base}.{_CANONICAL_EXT[fmt]}"
    return None
