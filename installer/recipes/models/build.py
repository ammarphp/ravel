"""Unpack every model archive, find the UFO folders, convert them to Python 3 with MadGraph 2.9, and test that each loads
in MadGraph 3.7 and 2.9 from a read-only folder. Used by recipes/models.sh.
    build.py ARCHIVES TOOLFOLDER JOBS
Writes TOOLFOLDER/models/ID (loads in at least one version), TOOLFOLDER/templates/ID (unfilled templates),
TOOLFOLDER/broken/ID (load in neither), and TOOLFOLDER/loads.tsv. A model that does not load as it is gets MadGraph's own
options in turn (-modelname for names that clash with MadGraph's, a name followed by -full for restriction cards that do not fit); loads.tsv
holds the import argument that worked, with {} for the folder."""
import concurrent.futures as cf, os, re, shutil, stat, sys, tarfile, zipfile
from pathlib import Path

import mgrun

ARCH, T, JOBS = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
WORK = Path.cwd() / "models-build"  # the recipe starts in an empty folder that is removed afterwards
GENERIC = {"mg_model_templates", "ufo", "model", "models", "mg5", "mg5model", "madgraph", "files", "src"}


def chmod_rw(path):
    for root, dirs, files in os.walk(path):
        for n in (*dirs, *files):
            p = os.path.join(root, n)
            if not os.path.islink(p):
                os.chmod(p, os.stat(p).st_mode | stat.S_IRUSR | stat.S_IWUSR | (stat.S_IXUSR if os.path.isdir(p) else 0))
    os.chmod(path, 0o755)


def extract(path, dest):
    """A tar or zip file into dest. Names that leave dest, links that leave it, and Mac resource files are skipped."""
    dest.mkdir(parents=True)
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                n = i.filename
                if n.startswith("/") or ".." in Path(n).parts or "__MACOSX" in n or Path(n).name.startswith("._"):
                    continue
                z.extract(i, dest)
    else:
        with tarfile.open(path) as tf:
            keep = []
            for m in tf:
                if "__MACOSX" in m.name or Path(m.name).name.startswith("._"):
                    continue
                try:
                    tarfile.data_filter(m, str(dest))
                except tarfile.FilterError:
                    continue
                keep.append(m)
            tf.extractall(dest, members=keep, filter="data")
    chmod_rw(dest)


def ufo_folders(top):
    found = []
    for root, dirs, files in os.walk(top):
        if {"particles.py", "parameters.py", "vertices.py"} <= set(files):
            found.append(Path(root))
            dirs[:] = []
    return found


def mg(command, folder, cmds, limit=600, readonly=True):
    """One MadGraph session. Gives its whole output."""
    w = WORK / "run" / re.sub(r"\W", "_", f"{command}-{folder.name}-{abs(hash(tuple(cmds)))}")
    text = mgrun.session(command, w, cmds, limit, readonly)
    shutil.rmtree(w, ignore_errors=True)
    return text


def loads(text):
    return "Current model contains" in text and "TIMEOUT" not in text


def error(text):
    """MadGraph's own reason: the line after "str :" or the UFOError line, else the last line that names an error."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    for pattern in (r"str : (.*)", r"(UFOError : .*)", r"((?:\w+Error|Permission)[^\n]*)"):
        found = re.findall(pattern, text)
        if found:
            return found[-1].strip()[:200].replace("\t", " ")
    return "TIMEOUT" if "TIMEOUT" in text else "no answer"


FORMS = ["{}", "{} -modelname", "{}-full"]


def load(command, dest, first=(), readonly=True):
    """The first form of the import that loads, or None."""
    reason = ""
    for form in FORMS:
        text = mg(command, dest, [*first, f"import model {form.format(dest)}", "display particles"], readonly=readonly)
        if loads(text):
            return form, text, ""
        reason = reason or error(text)
    if "Read-only" in reason:  # the model writes into its own folder when it is imported: in a writable copy it shows its real fault
        copy = WORK / "rw" / dest.name
        shutil.copytree(dest, copy, symlinks=True)
        chmod_rw(copy)
        text = mg(command, copy, [*first, f"import model {copy}", "display particles"], readonly=False)
        reason = ("loads in a writable copy" if loads(text) else "needs a writable folder, and in a copy: " + error(text))
        shutil.rmtree(copy, ignore_errors=True)
    return None, "", reason


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    found, skipped = [], []
    files = sorted(p for p in ARCH.iterdir() if p.is_file())
    def one(f):
        d = WORK / "x" / f.name
        try:
            extract(f, d)
        except Exception as e:
            return f, [], f"cannot unpack: {e}"
        u = ufo_folders(d)
        return f, u, "" if u else "no UFO folder"
    with cf.ThreadPoolExecutor(JOBS) as pool:
        for f, u, why in pool.map(one, files):
            found += [(f, p) for p in u]
            if why:
                skipped.append((f.name, why))
    # names: the folder's own name, made of letters, digits and _ ; a generic name takes its parent's. The same name from two archives
    # (versions, copies) gets the archive's name, in the order of the archive names; a name still shared gets a number.
    def clean(s):
        return re.sub(r"[^A-Za-z0-9_]", "_", s)
    def stem(f):  # "5bd1f2ce_SMEFT__SMEFTsim_UFO.tar.gz" -> "SMEFTsim_UFO"
        return re.sub(r"\.(tar\.gz|tgz|tar|zip)(\.\d+)?$", "", re.sub(r"^[0-9a-f]{8}_(.*?__)?", "", f.name))
    base = {(f, p): clean(stem(f) if p.parent == WORK / "x" else p.name if p.name.lower() not in GENERIC else p.parent.name) for f, p in found}
    ids, taken = {}, {}
    for f, p in sorted(found, key=lambda fp: (fp[0].name, str(fp[1]))):
        v = base[f, p]
        if sum(b == v for b in base.values()) > 1:
            v = clean(f"{v}__{re.sub(r'^[0-9a-f]{8}_', '', f.name)}")
        taken[v] = taken.get(v, 0) + 1
        ids[f, p] = v if taken[v] == 1 else f"{v}_{taken[v]}"
    assert len(set(ids.values())) == len(ids), "model names are not unique"
    for sub in ("models", "templates", "broken"):
        (T / sub).mkdir(parents=True, exist_ok=True)
    # templates: the folder holds $placeholders and cannot be read as it is
    result = {}

    def convert(item):
        (f, p), mid = item
        text = (p / "parameters.py").read_text(errors="replace")
        if re.search(r"value\s*=\s*\$\w+", text):
            dest = T / "templates" / mid
            shutil.copytree(p, dest, symlinks=True)
            for up in (p.parent, p.parent.parent):  # the readme of the folder above says where the template comes from
                if (up / "README.md").is_file():
                    shutil.copy(up / "README.md", dest / "README.md")
                    break
            return mid, f, "template", "", ""
        dest = T / "models" / mid
        shutil.copytree(p, dest, symlinks=True)
        chmod_rw(dest)
        load("mg5_aMC-2.9", dest, ["set auto_convert_model T --no_save"], readonly=False)  # converts the files to Python 3 in place; --no_save leaves the configuration of MadGraph as it is
        for q in list(dest.iterdir()):
            if q.suffix == ".pkl" or q.name == "__pycache__":
                shutil.rmtree(q) if q.is_dir() else q.unlink()
        # The files keep their write bits on purpose: MadGraph's "output" copies the model into the process folder and writes into the copy,
        # and a copy of a read-only file cannot be written. The installation is read-only where it is mounted, and every test below is run so.
        chmod_rw(dest)
        a, ta, ea = load("mg5_aMC", dest)
        b, tb, eb = load("mg5_aMC-2.9", dest)
        n = re.search(r"Current model contains (\d+) particles", ta or tb)
        return mid, f, a or "no", b or "no", (n[1] if n else "0") + "\t" + ("" if a and b else ea if not a else eb)

    rows = []
    with cf.ThreadPoolExecutor(JOBS) as pool:
        for r in pool.map(convert, sorted(ids.items(), key=lambda kv: kv[1])):
            rows.append(r)
    out = ["id\tarchive\tloads_in_3.7.0\tloads_in_2.9.27\tparticles\terror"]
    for mid, f, a, b, rest in rows:
        if a == "template":
            out.append(f"{mid}\t{f.name}\ttemplate\ttemplate\t0\t")
        else:
            if a == "no" and b == "no":
                shutil.move(T / "models" / mid, T / "broken" / mid)
            out.append(f"{mid}\t{f.name}\t{a}\t{b}\t{rest}")
    (T / "loads.tsv").write_text("\n".join(out) + "\n")
    (T / "no-ufo.tsv").write_text("\n".join(f"{n}\t{w}" for n, w in skipped) + "\n")
    shutil.rmtree(WORK, ignore_errors=True)
    both = sum(r[2] != "no" and r[3] != "no" and r[2] != "template" for r in rows)
    only29 = sum(r[2] == "no" and r[3] != "no" for r in rows)
    print(f"models: {len(rows)} folders; load in both versions {both}, in 2.9.27 only {only29}, in neither {sum(r[2] == r[3] == 'no' for r in rows)}, "
          f"templates {sum(r[2] == 'template' for r in rows)}; {len(skipped)} archives hold no UFO folder")


main()
