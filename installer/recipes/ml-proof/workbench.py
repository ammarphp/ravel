"""The readiness check of the packages workers reach for in the main Python. Empty folder, no network. Every line has a known answer."""
import json, os, shutil, socket, subprocess, sys, tempfile, threading, time, http.server, socketserver

t0 = time.time()
import numpy as np, awkward as ak, uproot, pandas as pd, sympy, mpmath, particle, pdg, pylhe, pyhepmc, snakemake, hepdata_cli, cernopendata_client, aiohttp, pyarrow, openpyxl, uncertainties, fsspec, XRootD

# particle data: the Z mass of the PDG, in MeV
assert abs(particle.Particle.from_pdgid(23).mass - 91187.6) < 0.5, "Z mass"
# symbolic algebra: the width of the Z into one neutrino pair, G_F m_Z^3 / (12 sqrt(2) pi) = 0.1663 GeV (PDG: invisible width 0.5 GeV/3 = 0.1667 GeV)
G, m = sympy.symbols("G m", positive=True)
gamma = sympy.simplify(G*m**3/(12*sympy.sqrt(2)*sympy.pi)).subs({G: sympy.Rational("1.1663788e-5"), m: sympy.Rational("91.1876")})
assert abs(float(gamma) - 0.1663) < 0.002, gamma
assert abs(mpmath.mp.dps and mpmath.quad(lambda x: mpmath.exp(-x*x), [-mpmath.inf, mpmath.inf]) - mpmath.sqrt(mpmath.pi)) < 1e-12
# error propagation
u = uncertainties.ufloat(91.1876, 0.0021); assert abs((u/2).std_dev - 0.00105) < 1e-9
# an event file: two Z -> e e events written as LHE, read back, invariant mass 91.19 GeV
lhe = """<LesHouchesEvents version="3.0">
<init>
2212 2212 6500 6500 0 0 0 0 3 1
1.0 0.01 1.0 1
</init>
""" + "".join("""<event>
2 1 1.0 91.19 0.0078 0.118
 11 1 0 0 0 0 0.0 0.0 45.595 45.595 0.0 0 9
 -11 1 0 0 0 0 0.0 0.0 -45.595 45.595 0.0 0 9
</event>
""" for _ in range(2)) + "</LesHouchesEvents>\n"
open("z.lhe", "w").write(lhe)
events = list(pylhe.LHEFile.fromfile("z.lhe").events)
assert len(events) == 2, len(events)
for ev in events:
    p = [(q.e, q.px, q.py, q.pz) for q in ev.particles]
    mass = np.sqrt(sum(a[0] for a in p)**2 - sum(a[3] for a in p)**2)
    assert abs(mass - 91.19) < 0.01, mass
ge = pyhepmc.GenEvent(pyhepmc.Units.GEV, pyhepmc.Units.MM)
ge.add_particle(pyhepmc.GenParticle((0, 0, 45.6, 45.6), 11, 1)); 
with pyhepmc.open("z.hepmc", "w") as f: f.write(ge)
with pyhepmc.open("z.hepmc") as f: assert abs(next(iter(f)).particles[0].momentum.e - 45.6) < 1e-6
# tables: parquet and ROOT with the same numbers, a spreadsheet
tab = ak.Array({"pt": [1.0, 2.0, 3.0], "m": [91.2, 91.1, 91.3]})
ak.to_parquet(tab, "t.parquet"); assert abs(pd.read_parquet("t.parquet").m.mean() - 91.2) < 1e-9
pd.DataFrame({"a": [1, 2]}).to_excel("t.xlsx"); assert pd.read_excel("t.xlsx").a.sum() == 3
with uproot.recreate("z.root") as f: f["t"] = {"m": np.array([91.2, 91.1, 91.3])}
# open data: a ROOT file read over http, with the default handler and with the one the open-data guide names (loopback; no outside network)
class Ranges(http.server.BaseHTTPRequestHandler):
    """A file server that answers byte ranges, single and multipart, as the open-data servers do. Python's own server ignores the Range header."""
    def log_message(self, *a): pass
    def do_GET(self):
        data = open(os.path.join(os.getcwd(), self.path.lstrip("/")), "rb").read()
        spans = [tuple(int(v) if v else None for v in r.split("-")) for r in self.headers.get("Range", "bytes=").split("=")[1].split(",") if r]
        spans = [(a, b if b is not None else len(data) - 1) for a, b in spans]
        head = {"Accept-Ranges": "bytes"}
        if not spans:
            code, body = 200, data
        elif len(spans) == 1:
            code, body, head["Content-Range"] = 206, data[spans[0][0]:spans[0][1]+1], f"bytes {spans[0][0]}-{spans[0][1]}/{len(data)}"
        else:
            code, head["Content-Type"] = 206, "multipart/byteranges; boundary=B"
            body = b"".join(f"--B\r\nContent-Range: bytes {a}-{b}/{len(data)}\r\n\r\n".encode() + data[a:b+1] + b"\r\n" for a, b in spans) + b"--B--\r\n"
        self.send_response(code)
        for k, v in {**head, "Content-Length": str(len(body))}.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)
srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Ranges)
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_address[1]}/z.root"
for kw in ({}, {"handler": uproot.source.http.HTTPSource}, {"handler": uproot.source.fsspec.FSSpecSource}):  # the last one reads through aiohttp
    with uproot.open(url, **kw) as f: assert abs(f["t/m"].array().to_numpy().mean() - 91.2) < 1e-9
srv.shutdown()
# open data over root:// (the protocol of the CERN open-data servers): a local xrootd server, read with the handler the page names.
# This uproot hands root:// to fsspec-xrootd, which is not installed, unless it is given the XRootD source.
# A recorded run has only the loopback interface: no xrootd server starts there (it finds no interface) and no open data can be read there anyway.
network = len(socket.if_nameindex()) > 1
if network:
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    admin = tempfile.mkdtemp(dir="/tmp")  # xrootd makes a socket in it, and a path longer than about 100 characters fails
    open("x.cfg", "w").write(f"all.export {os.getcwd()}\nall.adminpath {admin}\nxrd.port {port}\nxrd.network localhost\nall.role server\noss.localroot /\n")
    xrd = subprocess.Popen(["xrootd", "-c", "x.cfg", "-l", "x.log", "-n", "t"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try: socket.create_connection(("127.0.0.1", port), 1).close(); break
            except OSError: time.sleep(0.2)
        else:
            raise RuntimeError("the xrootd server did not start: " + open("t/x.log").read()[-400:])
        with uproot.open(f"root://127.0.0.1:{port}/{os.getcwd()}/z.root", handler=uproot.source.xrootd.XRootDSource) as f:
            assert abs(f["t/m"].array().to_numpy().mean() - 91.2) < 1e-9
    finally:
        xrd.terminate(); shutil.rmtree(admin, ignore_errors=True)
# a PDF paper: the text comes out
import matplotlib; matplotlib.use("pdf"); import matplotlib.pyplot as plt
plt.figure().text(0.1, 0.5, "The Z boson mass is 91.19 GeV"); plt.savefig("paper.pdf")
assert "91.19 GeV" in subprocess.run(["pdftotext", "-layout", "paper.pdf", "-"], capture_output=True, text=True, check=True).stdout
# the workflow tool: two steps in order, two cores
open("Snakefile", "w").write('rule all:\n    input: "b.txt"\nrule a:\n    output: "a.txt"\n    shell: "echo 91 > {output}"\nrule b:\n    input: "a.txt"\n    output: "b.txt"\n    shell: "echo $(( $(cat {input}) + 1 )) > {output}"\n')
subprocess.run(["snakemake", "--cores", "2", "--quiet", "all"], check=True, capture_output=True)
assert open("b.txt").read().strip() == "92"
# the data clients start without a network
for c in (["hepdata-cli", "--help"], ["cernopendata-client", "version"]):
    subprocess.run(c, check=True, capture_output=True)
print(f"Main Python packages: workflow, open-data clients, particle data, event files, tables, symbolic algebra work, {time.time()-t0:.0f} s; root:// {'read' if network else 'not tried, no network'}; snakemake {snakemake.__version__ if hasattr(snakemake,'__version__') else ''}, aiohttp {aiohttp.__version__}, pyarrow {pyarrow.__version__}")
