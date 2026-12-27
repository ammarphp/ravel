"""Physics proofs of the theory tools. Usage: check.py spectrum | micromegas | maddm | higgs-eft | flavour. Run in an empty folder.
Prints one line and exits 1 if a number is off. A limit is never widened to make a check pass: a disagreement is reported.
Source of the numbers: the SPA convention paper, arXiv:hep-ph/0511344 (Eur. Phys. J. C46 (2006) 43), reference point SPS1a', Table 5 (masses)
and Tables 4 and 10 (decay of the second neutralino). Relic density of the same point: 0.10, as quoted in its text.
The light Higgs mass of that paper (116.0) is not compared: it was made in 2005 by FeynHiggs from SPheno's DR parameters read as on-shell.
Today's codes give 109.5 to 111.5 there, also from the published parameters. It is compared instead with the outputs that the authors of
SPheno 4.0.8 and SOFTSUSY 4.1.22 ship with these versions, which the same programs must reproduce."""
import glob, json, math, os, pathlib, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.environ.get("TOOLS") or os.path.dirname(os.path.dirname(HERE))
PUBLISHED = {1000021: 607.1, 1000022: 97.7, 1000023: 183.9, 1000024: 183.7, 2000011: 125.3, 1000015: 107.9, 1000006: 366.5}  # GeV, Table 5
SPEC = os.path.join(TOOLS, "spectrum")
REFERENCE = {"SPheno": ("etc/conda/test-files/spheno/0/input/LesHouches.in.GMSB", "etc/conda/test-files/spheno/0/output/SPheno.spc.GMSB"),
             "SOFTSUSY": ("share/softsusy/lesHouchesInput", "share/softsusy/lesHouchesOutput")}
WIDTH_N2, BR_N2_STAU = 0.083, 0.578  # GeV, and BR(chi20 -> stau1 tau), both signs summed: Table 10


def block(text, name):
    m = re.search(r"^block %s\b.*?(?=^block|^decay|\Z)" % name, text, re.S | re.I | re.M)
    return m[0] if m else ""


def masses(text):
    return {int(a): abs(float(b)) for a, b in re.findall(r"^\s+(\d+)\s+(\S+)\s+#", block(text, "MASS"), re.M)}


def spheno():
    shutil.copy(os.path.join(HERE, "sps1ap.in"), "LesHouches.in")
    subprocess.run(["SPheno", "LesHouches.in", "SPheno.spc"], check=True, capture_output=True)
    return open("SPheno.spc").read()


def spectrum():
    t, bad = spheno(), []
    mass = masses(t)
    for pdg, want in PUBLISHED.items():
        if abs(mass[pdg] / want - 1) > 0.025:
            bad.append(f"{pdg}: {mass[pdg]:.1f} against {want}")
    m = re.search(r"^DECAY\s+1000023\s+(\S+)", t, re.M); width = float(m[1])
    part = re.search(r"^DECAY\s+1000023.*?(?=^DECAY|\Z)", t, re.S | re.M)[0]
    stau = sum(float(a) for a in re.findall(r"^\s+(\S+)\s+2\s+-?1000015\s+-?15\s", part, re.M))
    if abs(width / WIDTH_N2 - 1) > 0.10: bad.append(f"width of chi20 {width:.4f} against {WIDTH_N2}")
    if abs(stau / BR_N2_STAU - 1) > 0.08: bad.append(f"BR(chi20 to stau tau) {stau:.3f} against {BR_N2_STAU}")
    v = subprocess.run("softpoint.x leshouches < LesHouches.in", shell=True, capture_output=True, text=True).stdout
    soft = masses(v)
    if abs(soft[1000021] / PUBLISHED[1000021] - 1) > 0.025: bad.append(f"SOFTSUSY gluino {soft[1000021]:.1f}")
    shutil.copy(os.path.join(SPEC, REFERENCE["SPheno"][0]), "LesHouches.in")
    subprocess.run(["SPheno", "LesHouches.in", "gmsb.spc"], check=True, capture_output=True)
    h = {"SPheno": masses(open("gmsb.spc").read())[25],
         "SOFTSUSY": masses(subprocess.run("softpoint.x leshouches < " + os.path.join(SPEC, REFERENCE["SOFTSUSY"][0]), shell=True, capture_output=True, text=True).stdout)[25]}
    for code, mh in h.items():
        want = masses(open(os.path.join(SPEC, REFERENCE[code][1])).read())[25]
        if abs(mh - want) > 0.01: bad.append(f"{code} h0 {mh:.3f} against its reference {want:.3f}")
    print(f"SPheno and SOFTSUSY, point SPS1a': gluino {mass[1000021]:.1f} (published 607.1), chi20 width {width:.4f} (0.083); "
          f"h0 of the reference points {h['SPheno']:.2f} and {h['SOFTSUSY']:.2f} (112.99 and 115.37)")
    sys.exit("; ".join(bad) if bad else 0)


def micromegas():
    """SPheno writes spectrum and decay table, FeynHiggs reads it and writes its Higgs masses and decays, micrOMEGAs reads SPheno's file: relic density.
    Not FeynHiggs's file: it rewrites the neutralino masses as well, and micrOMEGAs then gives 0.050 at this point, for the gap stau1 - chi10 decides it."""
    spheno()
    subprocess.run(["FeynHiggs", "SPheno.spc"], capture_output=True)
    fh = open("SPheno.spc.fh-001").read()
    assert re.search(r"^DECAY\s+25\s", fh, re.M), "FeynHiggs wrote no decay table"
    mh = masses(fh)[25]
    work = os.path.abspath("mm"); shutil.copytree(os.path.join(TOOLS, "micromegas", "micromegas"), work, symlinks=True)
    mine = dict(cwd=os.path.join(work, "MSSM"), capture_output=True, text=True)  # as a worker does it: built in the copy, every process as well
    subprocess.run(["in-env", "build", "make", "main=mssm.c"], check=True, **mine)
    out = subprocess.run(["in-env", "build", "./mssm", os.path.abspath("SPheno.spc")], **mine).stdout
    home = re.search('"(.+)"', open(os.path.join(work, "MSSM", "work", "path.c")).read())[1]  # where this program makes a process it does not have yet
    assert "Can not compile" not in out and os.path.samefile(home, os.path.join(work, "MSSM", "work")), f"a model built in a copy must make its processes there, not in {home}"
    omega = float(re.search(r"Omega_h2=\s*(\S+)", out)[1])
    print(f"SPheno -> micrOMEGAs 7.1.1, SPS1a': Omega h2 = {omega:.3f} (published 0.10, tolerance 0.02); FeynHiggs h0 {mh:.1f}")
    sys.exit(0 if abs(omega - 0.10) <= 0.02 else 1)


def maddm():
    """MadDM: <sigma v> of the lightest neutralino at SPS1a (the card of MadGraph's MSSM model) with m_chi10 = 100 GeV, as the paper assumes,
    summed over the final states, at v = 2e-5 c: 3.99e-28 cm3/s with MadDM 3.0, 3.92e-28 with micrOMEGAs 5.0 (arXiv:1804.00044, Table 1);
    within 5%. Methods: the fast one (inclusive), whose missing factor 2 the recipe restores, and at installation also the default (reshuffling)."""
    sv = {}
    for method in sys.argv[2:] or ["inclusive"]:
        shutil.copytree(os.path.join(TOOLS, "maddm", "test", "sps1a"), method, symlinks=True)
        card = re.sub(r"(?m)^(\s+1000022\s+)\S+", r"\g<1>1.000000e+02", open(f"{method}/Cards/param_card.dat").read())
        open(f"{method}/Cards/param_card.dat", "w").write(card)
        card = re.sub(r"(?m)^\s*\w+ = sigmav_method", f"   {method} = sigmav_method", open(f"{method}/Cards/maddm_card.dat").read())
        open(f"{method}/Cards/maddm_card.dat", "w").write(card)
        open("run.mdm", "w").write(f"launch {os.path.abspath(method)}\nindirect = sigmav\ndone\ndone\n")
        subprocess.run([os.path.join(TOOLS, "bin", "maddm"), "run.mdm"], capture_output=True, stdin=subprocess.DEVNULL, env=dict(os.environ, HOME=os.path.abspath(".")))
        out = open(sorted(glob.glob(f"{method}/output/run_*/MadDM_results.txt"), key=os.path.getmtime)[-1]).read()
        sv[method] = sum(float(a) for a in re.findall(r"^n1n1_\w+\s+= \[(\S+),", out, re.M))
    # The page's command on a new model of the library: a Dirac fermion of 200 GeV and a vector mediator of 1 TeV (DMsimp), couplings 1 and
    # 0.25 to every quark. <sigma v>(Xd Xd~ -> q q~) is s-wave: sum of N_c gX^2 gq^2 (2 m^2 + mq^2) sqrt(1 - mq^2/m^2) / (2 pi ((M^2 - 4 m^2)^2 + M^2 G^2)).
    open("new.mdm", "w").write(f"import model {TOOLS}/models/models/DMsimp_UFO__DMsimp__DMsimp_UFO_zip-full\ndefine darkmatter xd\n"
        "generate indirect_detection\noutput new\nlaunch new\nindirect = sigmav\nset MXd 200\nset MY1 1000\nset WY1 auto\nset gVXd 1\nset gAXd 0\n"
        "set MY0 5000\nset MXr 5000\nset MXc 5000\nset gSXr 0\nset gSXc 0\nset gSXd 0\nset gSg 0\nset gVXc 0\n"  # only the vector mediator
        + "".join(f"set g{k}{q}{i} {0.25 if k == 'V' else 0}\n" for k in "VAS" for q in "ud" for i in (11, 22, 33)) + "done\n")
    with open("new.log", "w") as log:
        subprocess.run([os.path.join(TOOLS, "bin", "maddm"), "new.mdm"], stdout=log, stderr=log, stdin=subprocess.DEVNULL, env=dict(os.environ, HOME=os.path.abspath(".")))
    results = sorted(glob.glob("new/output/run_*/MadDM_results.txt"))  # MadDM ends with status 0 also when it stopped half way
    if not results:
        sys.exit("maddm FILE.mdm made no result for a new model: " + (re.findall(r"(?m)^\w*Error.*", open("new.log").read()) or ["see new.log"])[-1][:200])
    got = float(re.search(r"^Total_xsec\s+= \[(\S+),", open(results[-1]).read(), re.M)[1])
    card = open("new/Cards/param_card.dat").read()
    mq, width = masses(card), float(re.search(r"(?m)^DECAY\s+9000009\s+(\S+)", card)[1])
    m, M = 200.0, 1000.0
    exact = sum(3 * 0.25**2 * (2*m*m + mq.get(q, 0)**2) * (1 - mq.get(q, 0)**2/m**2)**.5 for q in range(1, 7) if mq.get(q, 0) < m) \
        / (2*math.pi*((M*M - 4*m*m)**2 + (M*width)**2)) * 1.16733e-17  # GeV^-2 to cm3/s: (hbar c)^2 c
    print(f"MadDM 3.2.13, SPS1a with m_chi10 = 100 GeV: <sigma v> = {', '.join(f'{v:.3e} ({m})' for m, v in sv.items())} cm3/s (published 3.99e-28); "
          f"maddm FILE.mdm on DMsimp, Dirac DM of 200 GeV: {got:.3e} cm3/s (exact {exact:.3e})")
    sys.exit(0 if all(abs(v / 3.99e-28 - 1) <= 0.05 for v in sv.values()) and abs(got / exact - 1) <= 0.03 else 1)


def higgs_eft():
    """HiggsSignals 1.2: the measured mass 125.13 +- 0.11 GeV (PDG 2026) gives chi2 = 4 exactly for a Higgs boson 0.22 GeV heavier.
    A fit of kappa_V and kappa_F to all 212 measurements, against ATLAS, Nature 607 (2022) 52 (arXiv:2207.00092): kappa_V = 1.035 +- 0.031,
    kappa_F = 0.95 +- 0.05, accepted within 2 sigma (the fit also holds the measurements of CMS, so it is not the same number).
    SMEFiT: individual linear 95% interval of c_tG from the database's runcard of arXiv:2404.12809, Table 3.4: [0.004, 0.084], each end within 0.010.
    The runcard is older than the database: its four-top data are taken at LO (no NLO tables there now) and alpha_EW (no theory file) is left out.
    HiggsBounds 1.8: a scalar of 2 TeV made by gluon fusion alone and decaying to W W alone. CMS excludes sigma x BR above 0.95475 fb there
    (arXiv:2109.06055, HEPData 10.17182/hepdata.102645.v1/t3; expected 1.4375 fb). At 1.2 and 0.8 times that limit the observed ratio must be
    1.2 and 0.8 within 0.01, the expected one that divided by 1.4375 fb, and the first point excluded, the second allowed."""
    import numpy, yaml, Higgs.bounds as HB, Higgs.predictions as HP, Higgs.signals as HS, smefit.log, smefit.runner
    from scipy.optimize import minimize
    signals, bad = HS.Signals(os.environ["HS_DATA"]), []
    mass = [x for x in signals.measurements() if x.reference() == "PDG 2026"][0]
    def higgs(kv=1.0, kf=1.0, m=125.13):
        p = HP.Predictions(); h = p.addParticle(HP.NeutralScalar("h", "even")); h.setMass(m); h.setMassUnc(0)
        c = HP.NeutralEffectiveCouplings()
        for f in ("WW", "ZZ"): setattr(c, f, kv)
        for f in ("tt", "bb", "cc", "ss", "uu", "dd", "tautau", "mumu", "ee"): setattr(c, f, kf)
        HP.effectiveCouplingInput(h, c); return p  # gg -> h and h -> gamma gamma follow from these couplings
    dchi2 = mass(higgs(m=125.35)) - mass(higgs())
    if abs(dchi2 - 4) > 0.01: bad.append(f"mass chi2 {dchi2:.3f} against 4")
    kv, kf = minimize(lambda x: signals(higgs(*x)), [1, 1], method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-4)).x
    if abs(kv - 1.035) > 2 * 0.031 or abs(kf - 0.95) > 2 * 0.05: bad.append(f"kappa_V {kv:.3f}, kappa_F {kf:.3f}")
    bounds, hb = HB.Bounds(os.environ["HB_DATA"]), {}
    for f in (1.2, 0.8):
        p = HP.Predictions(); h = p.addParticle(HP.NeutralScalar("H", "even")); h.setMass(2000.0)
        h.setCxn(HP.Collider.LHC13, HP.Production.ggH, f * 0.95475e-3); h.setDecayWidth(HP.Decay.WW, 1.0)  # pb; a decay width of any size gives BR = 1
        r = bounds(p); a = [x for x in r.appliedLimits if x.limit().id() == 2109060551][0]
        hb[f] = a.obsRatio()
        if abs(a.obsRatio() - f) > 0.01 or abs(a.expRatio() - f * 0.95475 / 1.4375) > 0.01 or r.allowed != (f < 1): bad.append(f"HiggsBounds at {f}: {a.obsRatio():.3f}")
    db = os.environ["SMEFIT_DATABASE"]
    card = yaml.safe_load(open(os.path.join(db, "runcards", "A_LHC_NLO_LIN_IND.yaml")))
    for d in card["datasets"]:
        if "_tttt_" in d["name"] and d["order"] == "NLO_QCD" and "NLO_QCD" not in open(os.path.join(db, "theory", d["name"] + ".json")).read(200000): d["order"] = "LO"
    card["datasets"] = [d for d in card["datasets"] if os.path.exists(os.path.join(db, "theory", d["name"] + ".json"))]
    card.update(result_ID="ctG", result_path=os.path.abspath("smefit"), data_path=os.path.join(db, "commondata"), theory_path=os.path.join(db, "theory"),
                coefficients={"OtG": card["coefficients"]["OtG"]})
    yaml.safe_dump(card, open("ctG.yaml", "w"))
    smefit.log.setup_console("smefit.log")
    numpy.random.seed(1)  # SMEFiT draws its samples from the analytic solution; a fixed seed makes the interval repeatable
    smefit.runner.Runner.from_file(pathlib.Path("ctG.yaml").absolute()).run_analysis("A")
    s = numpy.array(json.load(open("smefit/ctG/fit_results.json"))["samples"]["OtG"])
    lo, hi = s.mean() - 1.96 * s.std(), s.mean() + 1.96 * s.std()
    if abs(lo - 0.004) > 0.010 or abs(hi - 0.084) > 0.010: bad.append(f"c_tG [{lo:.3f}, {hi:.3f}] against [0.004, 0.084]")
    print(f"HiggsBounds: obsRatio {hb[1.2]:.3f}, {hb[0.8]:.3f} (1.2, 0.8); HiggsSignals: mass chi2 {dchi2:.2f} (4), kappa_V {kv:.3f} (1.035), "
          f"kappa_F {kf:.3f} (0.95); SMEFiT c_tG [{lo:.3f}, {hi:.3f}] ([0.004, 0.084])")
    sys.exit("; ".join(bad) if bad else 0)


def flavour():
    """flavio: SM branching ratio of Bs -> mu mu, time-integrated, 3.66 +- 0.14 e-9 (Beneke, Bobeth, Szafron, arXiv:1908.07011); within 2 sigma.
    smelli: the pull of LHCb's R_K in 1.1-6 GeV2, 0.949 +0.042 -0.041 (stat) +- 0.022 (syst) (arXiv:2212.09152), against R_K = 1.000 of the SM:
    0.051 / 0.047 = 1.09 sigma, computed by hand from the published numbers; within 0.2."""
    import flavio, smelli
    bad, br = [], flavio.sm_prediction("BR(Bs->mumu)")
    if abs(br - 3.66e-9) > 2 * 0.14e-9: bad.append(f"BR(Bs->mumu) {br:.3e}")
    table = smelli.GlobalLikelihood(include_likelihoods=["likelihood_lfu_fcnc.yaml"]).parameter_point({}, 91.1876).obstable()
    pull = dict(zip(map(str, table.index), table["pull exp."]))["('<Rmue>(B+->Kll)', 1.1, 6.0)"]
    if abs(pull - 1.09) > 0.2: bad.append(f"pull of R_K {pull:.2f}")
    print(f"flavio {flavio.__version__}: BR(Bs->mumu) = {br:.3e} (3.66e-9); smelli {smelli.__version__}: pull of R_K[1.1,6] {pull:.2f} (1.09)")
    sys.exit("; ".join(bad) if bad else 0)


globals()[sys.argv[1].replace("-", "_")]()
