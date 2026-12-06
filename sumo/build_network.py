"""Build the 4-phase intersection SUMO network (.net.xml) using netconvert."""

from pathlib import Path
import shutil
import subprocess
import sys


def build_network() -> Path:
    base_dir = Path(__file__).resolve().parent
    net_dir = base_dir / "network"

    netconvert = shutil.which("netconvert")
    if netconvert is None:
        venv_bin = Path(sys.executable).parent / "netconvert"
        if venv_bin.exists():
            netconvert = str(venv_bin)
        else:
            raise FileNotFoundError(
                "netconvert not found. Activate .venv or install eclipse-sumo."
            )

    output_net = net_dir / "intersection.net.xml"
    cmd = [
        netconvert,
        "--node-files", str(net_dir / "intersection.nod.xml"),
        "--edge-files", str(net_dir / "intersection.edg.xml"),
        "--connection-files", str(net_dir / "intersection.con.xml"),
        "--tllogic-files", str(net_dir / "intersection.tll.xml"),
        "--output-file", str(output_net),
        "--no-turnarounds", "true",
    ]

    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    print(f"Network generated successfully: {output_net}")
    return output_net


if __name__ == "__main__":
    build_network()
