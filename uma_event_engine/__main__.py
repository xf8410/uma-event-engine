"""CLI: python3 -m uma_event_engine [--json] character|event|rival|hidden|skill|manifest <query>"""
import json, sys
from . import EventEngine

def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in args; args = [a for a in args if a != "--json"]
    cmd = args[0] if args else "manifest"; q = args[1] if len(args) > 1 else ""
    eng = EventEngine()
    fn = {"character": eng.character, "event": eng.event, "story": eng.story, "rival": eng.rival,
          "rival-skills": eng.rival_skills, "hidden": eng.hidden, "skill": eng.skill}.get(cmd)
    result = eng.manifest() if cmd == "manifest" else fn(q) if fn else {"error": f"unknown command {cmd}"}
    print(json.dumps(result, ensure_ascii=False, indent=2 if as_json else None))
    return 0 if fn or cmd == "manifest" else 2

if __name__ == "__main__":
    raise SystemExit(main())
