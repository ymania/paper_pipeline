"""Extract only public test members, verifying each member's ZIP CRC on read."""

import sys
from pathlib import Path
import zipfile

out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(sys.argv[1]) as z:
    for i in (0, 2, 3, 7):
        for member in (
            f"gml/Building_{i}.gml",
            f"pointcloud/test/bldg_{i}_lazy_labeled_test.laz",
        ):
            (out / Path(member).name).write_bytes(z.read(member))
