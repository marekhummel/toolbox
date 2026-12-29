import re
from os import listdir, rename
from os.path import isfile, join

path = r"D:\OneDrive\Pictures\Scan\Sammelbuch\Tickets"
pattern = r"^IMG_(\d{4})\.jpg$"

for f in sorted(listdir(path)):
    full = join(path, f)
    match = re.fullmatch(pattern, f)
    if not match or not isfile(full):
        continue

    number = int(match[1])
    if number > 16:
        new_name = f"IMG_{number - 1:04d}.jpg"
        rename(full, join(path, new_name))
        print(f, new_name)
