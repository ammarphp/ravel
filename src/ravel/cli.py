"""One entry point for the installed service. All mutation goes through the graph."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

from pathlib import Path

from . import repair

try:
    from . import press
    from .bindings import status
    from .events import Busy
    from .page import combined, in_full, together, write
    from .service import Study
except Exception as err:  # a changed program that does not load gives way to the one before it, and the same command runs again
    repair.back(err, argv=sys.orig_argv[1:])
    raise

def several(ap, args, apps):
    """-w names a folder in which studies lie side by side: where each of them is, one page for all that wait, and one yes to those whose numbers a person gives.

    The answer goes to each study by the command for one study, which alone records it. On a cluster each goes on as a batch job of its own."""
    if args.cmd == "status":
        return {name: status(app.view()).get("now", "The study has not begun.") for name, app in apps.items()}
    if args.cmd == "checkin":
        return {"page": str(together(apps, args.dest))}
    if args.cmd not in {"approve", "change"}:
        raise ValueError(f"{args.workspace} holds {len(apps)} studies: {', '.join(apps)}. Name one of them with -w, or a new folder for a new question")
    waits, numbers = {name: (combined(now["study"], c["basis"]), c["basis"]) for name, app in apps.items() if (c := (now := status(app.state())).get("checkin"))}, args.page.replace(",", " ").split()
    matches = {n: [name for name, (number, _) in waits.items() if len(n) >= 8 and number.startswith(n)] for n in numbers}
    chosen = {names[0]: n for n, names in matches.items() if len(names) == 1}
    if old := [n for n in numbers if n not in chosen.values()]:
        print(f"No study in {args.workspace} waits with the number {', '.join(old)}. That page may be out of date. checkin writes the current ones.", file=sys.stderr)
    job = shutil.which("ravel-job")
    runs = {name: subprocess.Popen([*(["sbatch", job] if job else [sys.argv[0]]), "-w", str(apps[name].store.root), args.cmd, waits[name][1], args.reason],
                                   stdout=subprocess.PIPE if job else subprocess.DEVNULL, text=True) for name in chosen}
    said = {name: run.communicate()[0] for name, run in runs.items()}
    print(json.dumps({name: (said[name].strip() or "It was not sent.") if job else status(apps[name].view())["now"] for name in runs}, indent=2), flush=True)
    sys.exit(bool(old) or not runs or any(run.returncode for run in runs.values()))


def main():
    os.umask(0o077)
    ap = argparse.ArgumentParser(prog="ravel", description=__doc__)
    ap.add_argument("-w", "--workspace", required=True, type=Path)
    ap.add_argument("--deliver", action="append", default=[], type=Path, help="replace this file at each release of its exact name")
    sub = ap.add_subparsers(dest="cmd", required=True)
    start = sub.add_parser("run",help="open a study and execute permitted work")
    start.add_argument("study",type=Path)
    start.add_argument("--profiles",required=True,type=Path)
    ask = sub.add_parser("ask",help="start a study from one request in your own words")
    ask.add_argument("question")
    ask.add_argument("--profiles",required=True,type=Path)
    ask.add_argument("--file",action="append",default=[],type=Path,help="a file to use, such as a model card, data or a paper")
    ask.add_argument("--paper",action=argparse.BooleanOptionalAction,default=True,help="write a short paper from the checked result")
    ask.add_argument("--early",action=argparse.BooleanOptionalAction,default=True,help="first reproduce part of a published figure")
    ask.add_argument("--hours",type=float,help="the time the whole study may take, in place of the site's")
    ask.add_argument("--checkins",action=argparse.BooleanOptionalAction,help="stop for you at the plan and at the early figure")
    ask.add_argument("--logs",action=argparse.BooleanOptionalAction,help="keep a log of how RAVEL behaved, to send to its developers")
    sub.add_parser("resume")
    sub.add_parser("paper",help="write a short paper from the result that is already out")
    sub.add_parser("graph")
    sub.add_parser("status")
    sub.add_parser("history").add_argument("--after",type=int,default=0)
    sub.add_parser("inspect").add_argument("field",nargs="?",default="work")
    sub.add_parser("read").add_argument("dest",type=Path)
    sub.add_parser("checkin",help="write the check-ins so far and the result, accepted or not, as pages with their figures, at any time").add_argument("dest",type=Path)
    for answer, text in (("approve","say go to the check-in page with this number"),("change","send that page back with your request")):
        reply = sub.add_parser(answer,help=text)
        reply.add_argument("page")
        reply.add_argument("reason")
    sub.add_parser("question",help="ask a specialist about the study at any time. The answer stands on the check-in page").add_argument("text")
    sub.add_parser("redirect",help="send the rest of a running study back to its planner with your words. Finished steps stay").add_argument("text")
    sub.add_parser("pause",help="nothing new starts and the study's batch jobs are cancelled. A run on this machine goes on to its end and is kept. Finished steps stay")
    sub.add_parser("continue",help="let a paused study go on, or one whose cause of failure you have mended").add_argument(
        "--hours",type=float,help="the time the study may go on from now, for one whose time is over")
    sub.add_parser("provisional",help="copy the best files there are at this moment, with what each one is").add_argument("dest",type=Path)
    sub.add_parser("workflow",help="write the folder that calculates the numbers of the answer again, for a study of any age").add_argument("dest",type=Path)
    log = sub.add_parser("logs",help="write the log of how RAVEL behaved in this study, to send to its developers")
    log.add_argument("dest",type=Path)
    log.add_argument("--with-texts",action="store_true",help="also the request, the plans, the replies and the programs")
    send = sub.add_parser("event",help="apply an operator event from JSON")
    send.add_argument("input",type=Path)
    send.add_argument("--version",type=int)
    send.add_argument("--token")
    args = ap.parse_args()
    if args.cmd not in {"status", "inspect", "history", "logs"}:
        repair.enter(args.workspace)
    carry_out(ap, args)


def carry_out(ap, args):
    if not (args.workspace/"study.sqlite3").exists() and (beside := sorted(args.workspace.glob("*/study.sqlite3"))):
        try:
            print(json.dumps(several(ap, args, {p.parent.name: Study(p.parent) for p in beside}), indent=2), flush=True)
        except (ValueError, FileExistsError) as refused:
            ap.error(str(refused))
        return
    if args.cmd == "logs":  # before anything opens the study: the log only reads it
        if not (args.workspace/"study.sqlite3").is_file():
            ap.error(f"there is no study in {args.workspace}")
        from .logs import pack as pack_log
        dest = args.dest/"ravel-log.tar.gz" if args.dest.is_dir() else args.dest
        print(json.dumps({"log": str(pack_log(args.workspace, dest, texts=args.with_texts))}))
        return
    app = Study(args.workspace, deliver=args.deliver)
    if args.cmd == "graph":
        print(app.graph.get_graph().draw_mermaid())
        return
    if args.cmd == "run":
        app.open(args.study,args.profiles)
    if args.cmd == "ask":
        try:
            app.ask(args.question,args.profiles,args.file,checkins=args.checkins,paper=args.paper,hours=args.hours,early=args.early,logs=args.logs)
        except (ValueError, OSError) as refused:  # a file or a typesetter that is not there, in plain words
            ap.error(str(refused))
    if args.cmd == "paper":
        press.ready()
        app.event("paper")
    if args.cmd in {"pause","continue"}:
        app.event("stop" if args.cmd=="pause" else "continue", **({"hours": args.hours} if getattr(args, "hours", None) else {}))
    if args.cmd in {"approve","change"}:
        basis = (status(app.state())["checkin"] or {}).get("basis","")
        if len(args.page) < 8 or not basis.startswith(args.page):
            ap.error("that page is out of date. Use checkin to write the current one")
        app.event("approve" if args.cmd=="approve" else "request_changes",basis=basis,reason=in_full(app.state(),args.reason))
    if args.cmd == "pause":  # no host may be alive to cancel the study's batch jobs
        result = app.drive(wait_for_jobs=False)
    elif args.cmd in {"resume","run","ask","paper","continue","approve","change"}:
        result = repair.finish(app)
    elif args.cmd == "status":
        result = status(app.view())
    elif args.cmd == "history":
        result = list(app.store.history(args.after))
    elif args.cmd == "inspect":
        result = app.state()[args.field]
    elif args.cmd in {"question","redirect"}:
        told = False
        while True:
            # A study that waits for you, or has ended, has no host. Then this command drives it until it rests again.
            idle = status(app.state())["flow"]["state"] != "working"
            try:
                s, _ = app.event(args.cmd,text=in_full(app.state(),args.text))
                break
            except ValueError as refused:  # said to the person in plain words, never as a traceback
                if idle or not isinstance(refused, Busy):
                    ap.error(str(refused))
                told = told or not print(f"Not yet: {refused}. Your words go in as soon as that is over.",file=sys.stderr,flush=True)
                time.sleep(10)
        result = repair.finish(app) if idle else status(app.view())
    elif args.cmd in {"read", "provisional", "workflow", "checkin"}:
        try:  # nothing to copy yet is said in plain words, never as a traceback
            result = {"page":str(write(app,args.dest))} if args.cmd == "checkin" else {"directory":str(getattr(app, args.cmd)(args.dest))}
            if args.cmd == "provisional":
                result["label"] = json.loads((Path(result["directory"])/"manifest.json").read_text())["label"]
        except (ValueError, FileExistsError) as refused:
            ap.error(str(refused))
    else:
        ev = json.loads(args.input.read_text())
        name = ev.pop("type")
        if name in {"receipt","open","unknown","start","hall"} or {"insist","order"} & ev.keys():
            ap.error("use run or resume for provider events")
        if name in {"grant","confirm"}:
            ev["source"] = app.store.put(Path(ev["source"]))
        app.event(name,token=args.token,version=args.version,**ev)
        result = status(app.view())
    print(json.dumps(result, indent=2, allow_nan=False), flush=True)
    if isinstance(result, dict) and result.get("checkin"):  # after a long record, the last line on the screen
        print(f"{result['now']} Write its page: ravel -w {args.workspace} checkin FOLDER", file=sys.stderr)


if __name__ == "__main__":
    main()
