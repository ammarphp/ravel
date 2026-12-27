#!/usr/bin/env python
"""griddata files SCOPE:NAME              the files of a dataset or container: address, bytes, events
griddata ami COMMAND [-key=value ...]    one command of the experiment's AMI server
The settings are the lines xcache, ami and vo under [griddata] in $RUCIO_CONFIG. The clients open the proxy; this program never does."""
import configparser
import os
import subprocess
import sys
from urllib.parse import urlsplit


def setting(name):
    settings = configparser.ConfigParser(interpolation=None)
    settings.read(os.environ.get("RUCIO_CONFIG", ""))
    return settings.get("griddata", name, fallback="").strip()


def proxy():
    if subprocess.run(["voms-proxy-info", "-exists"], capture_output=True).returncode:
        folder = os.environ.get("GRID_FOLDER")
        out = f"{folder}/x509up" if folder else os.environ.get("X509_USER_PROXY", "FILE")
        sys.exit("griddata: the grid proxy is missing or has run out. Only the person can make a new one. Ask them to type\n"
                 f"  voms-proxy-init -voms {setting('vo') or 'THEIR_EXPERIMENT'} -valid 96:00 -out {out}")


def files(did):
    from rucio.client import Client
    scope, colon, name = did.rstrip("/").partition(":")
    if not colon:
        sys.exit("griddata: give the name as SCOPE:NAME")
    client, cache = Client(), setting("xcache").rstrip("/")
    listed = list(client.list_files(scope, name))
    total = lambda key: None if any(f[key] is None for f in listed) else sum(f[key] for f in listed)
    size, events = total("bytes"), total("events")
    print(f"# {did}: {len(listed)} files, {'?' if size is None else format(size/1e9, '.3g')} GB, {'?' if events is None else events} events")
    print("# address\tbytes\tevents")
    address = {}
    for r in client.list_replicas([dict(scope=f["scope"], name=f["name"]) for f in listed], schemes=["root"]):
        disk = {p: v for p, v in r["pfns"].items() if v.get("type") != "TAPE"}  # a copy on tape cannot be read
        if disk:
            best = min(disk, key=lambda p: disk[p].get("priority", 0))
            address[r["scope"], r["name"]] = f"{cache}//{best}" if cache else best
    for f in listed:
        print(address.get((f["scope"], f["name"]), f"no-copy-on-disk:{f['name']}"), f["bytes"], f["events"], sep="\t")


def ami(command, *words):
    import pyAMI.client
    import pyAMI.config
    url = urlsplit(setting("ami"))
    if not url.hostname:
        sys.exit(f"griddata: no AMI server is set. Ask the person for the line `ami = https://SERVER:PORT/PATH` under [griddata] in {os.environ.get('GRID_FOLDER', 'the grid folder')}/rucio.cfg")
    pyAMI.config.endpoint_descrs["set"] = dict(prot=url.scheme, host=url.hostname, port=str(url.port or 443), path=url.path)
    quoted = ['{}="{}"'.format(*w.split("=", 1)) if "=" in w else w for w in words]
    print(pyAMI.client.Client("set").execute([command, *quoted], format="text"))


if __name__ == "__main__":
    what, given = {"files": files, "ami": ami}.get((sys.argv[1:] or [""])[0]), sys.argv[2:]
    if not what or not given:
        sys.exit(__doc__)
    proxy()
    what(*given)
