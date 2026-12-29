import re
import subprocess
from datetime import datetime
from pathlib import Path


def ping():
    p = subprocess.Popen("ping vodafone.de -n 10", stdout=subprocess.PIPE, shell=True)
    (output, _) = p.communicate()
    p.wait()
    ms = re.findall(r"(?:Minimum|Maximum|Average) = (\d+)ms", str(output), re.DOTALL)
    rrts = [int(i) for i in ms]
    nums = [str(i).rjust(3, " ") for i in rrts]

    times = " | ".join([f"{name} = {num}ms" for name, num in zip(["Min", "Max", "Avg"], nums)])
    line = f"[{datetime.now()}]:\t{times}"
    path = Path(__file__).resolve().parents[1] / "_out" / "ping" / "log.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    content = path.read_text() if path.exists() else ""
    if content:
        diff = datetime.now() - datetime.strptime(
            content.split("\n")[0][1:27], "%Y-%m-%d %H:%M:%S.%f"
        )
        if diff.seconds // 3600 > 5:
            line += "\n"
    path.write_text(line + "\n" + content)


if __name__ == "__main__":
    ping()
