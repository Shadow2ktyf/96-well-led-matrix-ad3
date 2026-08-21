import argparse
import json
import re
import struct
from pathlib import Path

from ole_inspect import CompoundFile, printable_records


def properties(record: str):
    result = {}
    for part in record.strip("|").split("|"):
        if "=" in part:
            key, value = part.split("=", 1)
            result[key] = value
    return result


def text_records(compound, stream):
    return [properties(r) for r in printable_records(compound.read_stream(compound.paths[stream]))]


def parse_pascal(data):
    if not data:
        return ""
    length = data[0]
    return data[1 : 1 + length].decode("utf-8", errors="replace")


def parse_pads(data):
    pads = []
    pos = 0
    while pos < len(data):
        if data[pos] != 2:
            raise ValueError(f"Unexpected pad record type {data[pos]} at offset {pos}")
        pos += 1
        subrecords = []
        for _ in range(5):
            if pos + 4 > len(data):
                raise ValueError("Truncated pad subrecord length")
            length = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            if pos + length > len(data):
                raise ValueError("Truncated pad subrecord payload")
            subrecords.append(data[pos : pos + length])
            pos += length

        # Full-stack pads can carry a sixth per-layer size/shape subrecord.
        if pos < len(data) and data[pos] != 2:
            length = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            subrecords.append(data[pos : pos + length])
            pos += length

        main = subrecords[4]
        if len(main) < 84:
            raise ValueError(f"Pad geometry subrecord too short: {len(main)}")
        pads.append(
            {
                "pad": parse_pascal(subrecords[0]),
                "layer_id": main[0],
                "net_id": struct.unpack_from("<h", main, 3)[0],
                "component_id": struct.unpack_from("<h", main, 7)[0],
                "x_mil": struct.unpack_from("<i", main, 13)[0] / 10000,
                "y_mil": struct.unpack_from("<i", main, 17)[0] / 10000,
                "top_x_mil": struct.unpack_from("<i", main, 21)[0] / 10000,
                "top_y_mil": struct.unpack_from("<i", main, 25)[0] / 10000,
                "hole_mil": struct.unpack_from("<i", main, 45)[0] / 10000,
                "rotation": struct.unpack_from("<d", main, 52)[0],
                "plated": main[60] == 1,
            }
        )
    return pads


def parse_vias(data):
    vias = []
    pos = 0
    while pos < len(data):
        if data[pos] != 3:
            raise ValueError(f"Unexpected via record type {data[pos]} at offset {pos}")
        pos += 1
        length = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        main = data[pos : pos + length]
        pos += length
        if len(main) < 31:
            raise ValueError(f"Via subrecord too short: {len(main)}")
        vias.append(
            {
                "net_id": struct.unpack_from("<h", main, 3)[0],
                "x_mil": struct.unpack_from("<i", main, 13)[0] / 10000,
                "y_mil": struct.unpack_from("<i", main, 17)[0] / 10000,
                "diameter_mil": struct.unpack_from("<i", main, 21)[0] / 10000,
                "hole_mil": struct.unpack_from("<i", main, 25)[0] / 10000,
                "start_layer_id": main[29],
                "end_layer_id": main[30],
            }
        )
    return vias


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--components", default=r"^(J2|U[1-6])$")
    parser.add_argument("--focus-power", action="store_true")
    parser.add_argument("--net")
    parser.add_argument("--no-component-list", action="store_true")
    args = parser.parse_args()

    compound = CompoundFile(args.file)
    components = [
        p for p in text_records(compound, "Components6/Data") if "SOURCEDESIGNATOR" in p
    ]
    nets = [p for p in text_records(compound, "Nets6/Data") if "NAME" in p]
    # PCB primitive net references are zero-based indexes into Nets6.
    # 0xFFFF is serialized as -1 and means unconnected.
    net_map = {index: net.get("NAME", "") for index, net in enumerate(nets)}
    net_map[-1] = "No Net"

    pads = parse_pads(compound.read_stream(compound.paths["Pads6/Data"]))
    vias = parse_vias(compound.read_stream(compound.paths["Vias6/Data"]))
    component_map = {
        index: comp.get("SOURCEDESIGNATOR", f"component_{index}")
        for index, comp in enumerate(components)
    }
    wanted = re.compile(args.components, re.IGNORECASE)

    selected_components = []
    for index, comp in enumerate(components):
        designator = comp.get("SOURCEDESIGNATOR", "")
        if wanted.search(designator):
            selected_components.append(
                {
                    "component_id": index,
                    "designator": designator,
                    "x": comp.get("X"),
                    "y": comp.get("Y"),
                    "rotation": comp.get("ROTATION"),
                    "pattern": comp.get("PATTERN"),
                }
            )

    selected_pads = []
    focus_pins = {
        "J2": {1, 2, 3},
        "U1": {1, 2, 12, 17, 18, 19, 27, 28},
        "U4": {1, 2, 12, 17, 18, 19, 27, 28},
        "U2": {8, 9, 10},
        "U3": {8, 9, 10},
        "U5": {8, 9, 10},
        "U6": {8, 9, 10},
    }
    for pad in pads:
        designator = component_map.get(pad["component_id"], "")
        net_name = net_map.get(pad["net_id"], f"unknown_net_{pad['net_id']}")
        if wanted.search(designator) and (args.net is None or net_name == args.net):
            if args.focus_power and pad["pad"].isdigit():
                if int(pad["pad"]) not in focus_pins.get(designator, set()):
                    continue
            selected_pads.append(
                {
                    **pad,
                    "component": designator,
                    "net": net_name,
                }
            )

    print(
        json.dumps(
            {
                "counts": {
                    "components": len(components),
                    "nets": len(nets),
                    "pads": len(pads),
                },
                "components": [] if args.no_component_list else selected_components,
                "pads": sorted(selected_pads, key=lambda p: (p["component"], int(p["pad"]) if p["pad"].isdigit() else p["pad"])),
                "vias": [
                    {**via, "net": net_map.get(via["net_id"], f"unknown_net_{via['net_id']}")}
                    for via in vias
                    if args.net is not None and net_map.get(via["net_id"]) == args.net
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
