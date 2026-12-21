# Inspection exports

[Docs](../README.md) · [Studies](studies.md) · [Uncertainty](uncertainty.md) · [As built](as-built.md) · [Inspection exports](inspection-exports.md)

A record can take its readings from a CSV file exported by the inspection system instead of listing them. Name each export once with the SHA-256 of its bytes, and give the record the ids it takes. [`atr42_wing_export.yaml`](../../cases/atr42_wing_export.yaml) takes the example's readings from [`atr42_wing_gauges.csv`](../../cases/atr42_wing_gauges.csv) and [`atr42_wing_texture.csv`](../../cases/atr42_wing_texture.csv).

```yaml
exports:
  gauges: {file: atr42_wing_gauges.csv, sha256: 5301c22a650f9dd1b4959f833d4c50dde0c4db759dc124b82099a791ad91d8be}
records:
  covers:
    readings: {export: gauges, ids: [CVR-01, CVR-02, CVR-03, CVR-04, CVR-05, CVR-06]}
    # effect, dimension, reduction, drawing_revision, inspection_station and instrument as for listed readings
```

| Column | Meaning |
|---|---|
| `id` | Required. The inspection system's feature or point id. A record takes every row whose id it lists. |
| `value` | A reading in the record's unit. Or: |
| `rms_um`, `skewness` | A texture reading. An export holds one kind. |
| `unit` | Optional. `mm`, or `um`, `µm` (micro sign) or `μm` (Greek mu). Each row a record takes must be in the record's unit; for texture the unit is that of rms. |
| `instrument` | Optional. Each row a record takes must name the record's instrument. |
| `area` | Optional. The relative area the row's point stands for. Read only for a record with `reduction: area_weighted_mean` that gives no areas by id, which then requires it; positive, and equal for the repeats of one point. Otherwise ignored, so the column alone changes nothing. |
| `point` | Optional. The point read, as text. Rows with the same id and point are [repeats](as-built.md) of one point and give one reading, their mean. A blank point is refused, and so are repeats of a texture patch. Without it, every row is its own reading. To leave a `point` column that does not mark repeats unread, give `columns` without it. |

Other columns, such as a date or operator, are ignored, and so are rows that no record lists.

### Another layout

An export in another layout is read as it is, so its hash still holds. Give the export `columns`, the heading for each role it should read, and say how the file is written if it is not plain comma-separated text. The example's texture export is a report with two lines above its headings, semicolons, decimal commas and the ISO 25178 names:

```yaml
  texture:
    file: atr42_wing_texture.csv
    sha256: cc6ee5e98e61165de3e8fedb38acd2d54cc8a79c5370d84aa01ba21d181ac5a7
    delimiter: semicolon
    decimal: comma
    heading_line: 3
    columns: {id: Patch, rms_um: "Sq [um]", skewness: Ssk, unit: Unit, instrument: Gauge}
```

A report that also ends with lines that are not data states its last line of data. For this file, the headings are on line 3 and the data end on line 5:

```text
Survey report;wing
Operator;A. N. Other
Patch;Sq [um];Ssk
PT-1;1,6;0,10
PT-2;1,9;0,25
End of report
```

```yaml
    heading_line: 3
    last_line: 5
```

With `columns`, only the mapped headings are read: `id`, and `value` or both `rms_um` and `skewness`, with `unit` and `instrument` checked only if mapped. Each mapped heading must appear exactly once; other headings may repeat or be blank. Headings match exactly, apart from surrounding spaces, and errors name the file's own heading. Quote ids and headings that YAML would read as a number or a yes/no, such as `"101"` or `"No"`; unquoted, they are refused. The mapped column must hold the reading itself in the record's unit. A deviation from nominal is not a reading, and nothing adds it to a nominal.

| Export field | Meaning |
|---|---|
| `file` | The file name beside the measurement file: `.csv`, `.tsv` or `.txt` in any case, with no folder. The whole file must be in its `encoding`, including lines and columns that are not read. |
| `encoding` | `utf-8` (default; a byte-order mark is allowed), `utf-16` (a byte-order mark is required, since without one the byte order is unknown), `windows-1252` or `iso-8859-1`. Digits, signs and delimiters are the same in all four, so a misstated single-byte encoding leaves the numbers alone; it garbles other characters, and a garbled unit or id is refused. |
| `sha256` | The SHA-256 of the file's bytes |
| `delimiter` | `comma` (default), `semicolon` or `tab` |
| `decimal` | `point` (default) or `comma`. A decimal comma needs a semicolon or tab delimiter. With it, `1,5` reads as 1.5 and `1.5` is refused, as is any digit grouping such as `1.234,5`. |
| `heading_line` | The line that holds the headings, counted from 1 (default). Lines above it are skipped whatever they hold; error messages count lines in the whole file. Every line below it must be a full row or empty, so a trailer such as an end-of-report line is refused unless `last_line` cuts it off. |
| `last_line` | Optional. The last line of data, counted in the whole file as `heading_line` is, and below it. Lines below are not read as rows, so a trailer may hold anything, a stray quote included. The study stops if the file ends above it, or if a line below it has, in its id column, an id a record takes: a row cut off by a wrong number would otherwise be lost silently. The file's bytes are pinned by its hash, so the number stays exact; the whole file is still decoded and checked for NUL characters. Without it, every line below the headings is read. |
| `columns` | Optional heading for each role, above |

- **Identity.** The file sits beside the measurement file and is named without a folder. If its bytes do not match the stated SHA-256 the study stops, so no reading changes unless the measurement file changes too. Compute the hash with `sha256sum file.csv` or `python -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" file.csv`. Keep the bytes as exported: an editor or checkout that converts line endings changes the hash.
- **Order.** Rows are read in file order, whatever the order of `ids`, so the readings equal a listed file written in that order.
- **Cells.** Each reading is a plain decimal number. Blanks, `nan`, `inf` and digit separators are refused with the file and line, as are a row of the wrong length, a unit or instrument that disagrees with the record, a listed id with no row, an id taken by two records, and an export that no record uses. Each row must sit on one line: a quoted cell that runs over a line end is refused, so an unbalanced quote cannot join the following lines into one cell and hide their rows. A NUL character and a cell longer than 131,072 characters are refused.
- **Replay.** The export is read once, when the measurement file is loaded. `measurements.snapshot.json` keeps the readings, each record's `source` and the export's file and hash, so the study verifies without the CSV. A rerun needs it: a snapshot whose readings came from an export is refused as a measurement file, because the hash cannot be checked again. `records.csv` and the page name the export and hash behind each record. The cases are those of the same readings listed.
