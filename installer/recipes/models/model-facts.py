"""The facts of one model as MadGraph reads it, printed as one JSON line. Run with the Python of the MadGraph that loads the model:
    model-facts.py MADGRAPH_FOLDER IMPORT_ARGUMENT
particles (MadGraph's own names, PDG number, spin 2s+1, colour, charge, default mass and width), whether the model can do NLO in QCD,
and for each particle that is not in the Standard Model the kinds of Standard Model fields it meets in one vertex (q, l, nu, g, a, z, w, h)."""
import contextlib, io, json, sys

sys.path.insert(0, sys.argv[1])
import madgraph.interface.master_interface as mi
import models.model_reader as mr

with contextlib.redirect_stdout(io.StringIO()):
    cmd = mi.MasterCmd()
    cmd.exec_cmd("set automatic_html_opening False")
    cmd.exec_cmd(f"import model {sys.argv[2]}")  # a folder, with the option that loads it if one is needed
model = cmd._curr_model
values = mr.ModelReader(model)
values.set_parameters_and_couplings()
value = values.get("parameter_dict")
SM = {1: "q", 2: "q", 3: "q", 4: "q", 5: "q", 6: "q", 11: "l", 13: "l", 15: "l", 12: "nu", 14: "nu", 16: "nu", 21: "g", 22: "a", 23: "z", 24: "w", 25: "h"}
particles, new = [], {}
for p in model.get("particles"):
    if p.get("type") in ("ghost", "goldstone") or not p.get("is_part"):
        continue
    pdg, mass, width = p.get("pdg_code"), p.get("mass"), p.get("width")
    row = dict(name=p.get("name"), anti=p.get("antiname"), pdg=pdg, spin=p.get("spin"), color=p.get("color"), charge=round(float(p.get("charge")), 3),
               mass=abs(value.get(mass, 0)) if mass != "ZERO" else 0, width=abs(value.get(width, 0)) if width != "ZERO" else 0, self=bool(p.get("self_antipart")))
    particles.append(row)
    if abs(pdg) not in SM and abs(pdg) not in (250, 251):  # 250 and 251 are the Goldstone bosons of FeynRules
        new[abs(pdg)] = dict(row, single=set(), pairs=0)
for inter in model.get("interactions"):
    ids = [abs(q.get("pdg_code")) for q in inter.get("particles")]
    mine = [i for i in ids if i in new]
    for i in mine:
        if len(mine) == 1 and all(j in SM for j in ids if j not in new):
            new[i]["single"].add("+".join(sorted(SM[j] for j in ids if j in SM)))
        else:
            new[i]["pairs"] += 1
for v in new.values():
    v["single"] = sorted(v["single"])
print("FACTS " + json.dumps(dict(particles=particles, new=sorted(new.values(), key=lambda v: (v["mass"] == 0, v["mass"])), nlo=bool(model["perturbation_couplings"]) if "perturbation_couplings" in model.keys() else False,
                      orders=sorted(model.get("coupling_orders")), interactions=len(model.get("interactions")))))
