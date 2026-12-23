"""Read a delimited text export: its bytes checked against a stated SHA-256, one record per line, its headings
by role and its numbers in a stated decimal style."""
import csv
import re
from io import StringIO

from .provenance import digest

ROLES = ("id", "point", "value", "rms_um", "skewness", "unit", "instrument", "area")
NUMBER = {"point": re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?"),
          "comma": re.compile(r"[+-]?(\d+,?\d*|,\d+)([eE][+-]?\d+)?")}
DELIMITERS = {"comma": ",", "semicolon": ";", "tab": "\t"}
CODECS = {"utf-8": "utf-8-sig", "utf-16": "utf-16", "windows-1252": "cp1252", "iso-8859-1": "latin-1"}


def read_cell(where, row, role, headings, decimal):
    text = row[role]
    if not NUMBER[decimal].fullmatch(text):
        raise ValueError(f"{where}: {headings[role]} {text!r} is not a number with a decimal {decimal}")
    return float(text.replace(",", "."))


def _headings(file, head, columns):
    """Each role read and the heading it is read from, with whether the export holds texture readings."""
    if columns is None:
        if len(set(head)) != len(head):
            raise ValueError(f"{file}: a column is named twice")
        texture = {"rms_um", "skewness"} <= set(head)
        if "id" not in head or texture == ("value" in head):
            raise ValueError(f"{file}: needs an id column and either value or rms_um and skewness")
        return texture, {role: role for role in ROLES if role in head}
    headings = {role: heading for role, heading in columns.model_dump().items() if heading is not None}
    for role, heading in headings.items():
        if head.count(heading) != 1:
            raise ValueError(f"{file}: the {role} heading {heading!r} appears {head.count(heading)} times, not once")
    return columns.value is None, headings


def read_records(reader, file, offset):
    """Each record of an export with its line number in the file. A record must sit on one line: an unbalanced quote
    would otherwise join the lines after it into one cell and hide their rows. Parser errors name the line."""
    last = 0
    while True:
        try:
            cells = next(reader)
        except StopIteration:
            return
        except csv.Error as exc:
            raise ValueError(f"{file} line {reader.line_num + offset}: {exc}") from None
        if reader.line_num != last + 1:
            raise ValueError(f"{file} line {last + 1 + offset}: a quoted cell runs on to line {reader.line_num + offset}; "
                             "an unbalanced quote would hide the rows after it")
        last = reader.line_num
        yield reader.line_num + offset, cells


def read_export(folder, name, export):
    """The kind of an export (number or texture), the headings read, its rows by role with their line numbers, and
    each line below a stated last line with its id cell, once its bytes match. Lines below the last line are not
    parsed, so a stray quote there cannot reach a row; only their id cell is taken, by a plain split, for the check
    that no record loses a row to the cut."""
    try:
        data = (folder / export.file).read_bytes()
    except OSError as exc:
        raise ValueError(f"Export {name}: cannot read {export.file}: {exc.strerror}") from None
    if digest(data) != export.sha256:
        raise ValueError(f"Export {name}: {export.file} has SHA-256 {digest(data)}, not the stated {export.sha256}")
    if export.encoding == "utf-16" and data[:2] not in (b"\xff\xfe", b"\xfe\xff"):
        raise ValueError(f"Export {name}: {export.file} has no UTF-16 byte-order mark, so its byte order is unknown")
    try:
        text = data.decode(CODECS[export.encoding])
    except UnicodeDecodeError:
        raise ValueError(f"Export {name}: {export.file} is not {export.encoding.upper()} text") from None
    if "\x00" in text:
        raise ValueError(f"Export {name}: {export.file} contains a NUL character")
    lines = StringIO(text, newline="").readlines()
    if len(lines) < export.heading_line - 1:
        raise ValueError(f"{export.file} ends before its heading line {export.heading_line}")
    if export.last_line is not None and len(lines) < export.last_line:
        raise ValueError(f"{export.file} ends at line {len(lines)}, before its last line {export.last_line}")
    offset = export.heading_line - 1
    records = read_records(csv.reader(iter(lines[offset:export.last_line]), delimiter=DELIMITERS[export.delimiter]),
                       export.file, offset)
    head = [h.strip() for h in next(records, (0, []))[1]]
    texture, headings = _headings(export.file, head, export.columns)
    index = {role: head.index(heading) for role, heading in headings.items()}
    rows = []
    for line, cells in records:
        if not cells:
            continue
        if len(cells) != len(head):
            raise ValueError(f"{export.file} line {line}: {len(cells)} cells for {len(head)} columns")
        rows.append((line, {role: cells[i].strip() for role, i in index.items()}))
    below = []
    if export.last_line is not None:
        for line, text in enumerate(lines[export.last_line:], export.last_line + 1):
            cells = text.rstrip("\r\n").split(DELIMITERS[export.delimiter])
            if index["id"] < len(cells):
                below.append((line, cells[index["id"]].strip().strip('"').strip()))
    return texture, headings, rows, below
