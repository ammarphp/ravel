"""Fill one of the two dark-shower templates (DMsimp_SVJ_t, DMsimp_SVJ_s_spin1) with masses and couplings.
    fill-svj TEMPLATE_FOLDER NEW_FOLDER name=value ...
mediator_mass, dark_quark_mass (and dark_yukawa for the t-channel template) are required. Any other name=value sets the default of
that external parameter. Then: import model NEW_FOLDER"""
import re, shutil, string, sys
from pathlib import Path

src, dst, pairs = Path(sys.argv[1]), Path(sys.argv[2]), dict(a.split("=", 1) for a in sys.argv[3:])
text = (src / "parameters.py").read_text()
need = set(re.findall(r"\$(\w+)", text))
if missing := need - pairs.keys():
    sys.exit(f"fill-svj: give {', '.join(sorted(missing))}")
text = string.Template(text).substitute({k: pairs.pop(k) for k in need})
for name, value in pairs.items():
    text, n = re.subn(rf"(Parameter\(name = '{re.escape(name)}',.*?value = )[^,\n]+", rf"\g<1>{value}", text, count=1, flags=re.S)
    if not n:
        sys.exit(f"fill-svj: the model has no parameter {name}")
shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.pkl", "__pycache__"))
(dst / "parameters.py").write_text(text)
print(f"filled {dst}")
