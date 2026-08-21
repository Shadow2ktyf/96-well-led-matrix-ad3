import argparse
import json
import re
from pathlib import Path

from ole_inspect import CompoundFile, printable_records


def property_value(record: str, name: str):
    match = re.search(rf"(?:^|\|){re.escape(name)}=([^|]*)", record)
    return match.group(1) if match else None


def component_rows(path: Path):
    compound = CompoundFile(path)
    records = printable_records(compound.read_stream(compound.paths["FileHeader"]))
    starts = [index for index, record in enumerate(records) if record.startswith("|RECORD=1|")]
    starts.append(len(records))
    rows = []

    for start, end in zip(starts, starts[1:]):
        header = records[start]
        children = records[start + 1 : end]
        named_values = {}
        pins = []
        for child in children:
            name = property_value(child, "Name")
            if name:
                named_values.setdefault(name, property_value(child, "Text"))
            if child.startswith("|RECORD=2|"):
                pins.append(
                    {
                        "designator": property_value(child, "Designator"),
                        "name": property_value(child, "Name"),
                        "x": property_value(child, "Location.X"),
                        "y": property_value(child, "Location.Y"),
                    }
                )
        rows.append(
            {
                "designator": named_values.get("Designator"),
                "value": named_values.get("Value"),
                "comment": named_values.get("Comment"),
                "library_reference": property_value(header, "LibReference"),
                "description": property_value(header, "ComponentDescription"),
                "index_in_sheet": property_value(header, "IndexInSheet"),
                "x": property_value(header, "Location.X"),
                "y": property_value(header, "Location.Y"),
                "orientation": property_value(header, "Orientation"),
                "pins": pins,
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--designator", default=".*")
    parser.add_argument("--library-reference", default=".*")
    args = parser.parse_args()

    designator = re.compile(args.designator, re.IGNORECASE)
    library_reference = re.compile(args.library_reference, re.IGNORECASE)
    rows = [
        row
        for row in component_rows(args.file)
        if designator.search(row["designator"] or "")
        and library_reference.search(row["library_reference"] or "")
    ]
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
