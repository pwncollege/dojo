import argparse
import os
import sys
import requests
import re
from typing import Any

DOJO_API = "http://pwn.college:80/pwncollege_api/v1"
DOJO_AUTH_TOKEN = os.environ.get("DOJO_AUTH_TOKEN")
DOJO_HOST = os.environ.get("DOJO_HOST")

HEADERS = {"Authorization": f"Bearer {DOJO_AUTH_TOKEN}"}
if DOJO_HOST:
    HEADERS["Host"] = DOJO_HOST

def whoami():
    response = requests.get(
        f"{DOJO_API}/users/me",
        headers=HEADERS,
        timeout=5.0,
    )
    data = response.json()
    if not response.ok:
        sys.exit(data.get("error", "Unknown error"))
    print(f"You are the epic hacker {data['name']} ({data['id']}).")

def llm_usage():
    response = requests.get(
        f"{DOJO_API}/llm/usage",
        headers=HEADERS,
        timeout=10.0,
    )
    data = response.json()
    if not response.ok:
        sys.exit(data.get("error", "Unable to get managed LLM usage."))

    print("Managed LLM usage")
    print(f"Spend:              ${data['spend']:.6f}")
    print(f"Input tokens:       {data['prompt_tokens']:,}")
    print(f"  Cache reads:      {data['cache_read_input_tokens']:,}")
    print(f"  Cache writes:     {data['cache_creation_input_tokens']:,}")
    print(f"Output tokens:      {data['completion_tokens']:,}")
    print(f"Total tokens:       {data['total_tokens']:,}")
    print(f"Requests:           {data['api_requests']:,}")
    print(f"  Successful:       {data['successful_requests']:,}")
    print(f"  Failed:           {data['failed_requests']:,}")

    if data["models"]:
        print("\nBy model")
        model_width = max(len(model["model"]) for model in data["models"])
        for model in data["models"]:
            print(
                f"{model['model']:<{model_width}}  "
                f"${model['spend']:>12.6f}  "
                f"{model['total_tokens']:>14,} tokens"
            )

def get_current_challenge() -> dict[str, str]:
    response = requests.get(
        f"{DOJO_API}/docker",
        headers=HEADERS,
        timeout = 5.0
    )
    if not response.ok:
        sys.exit("Failed to get the current challenge.")
    return response.json()

def solve(args : argparse.Namespace):
    # Check for practice flag.
    if args.flag in ["pwn.college{practice}", "practice"]:
        sys.exit("This is the practice flag!\n\nStart the challenge again in normal mode to get the real flag.\n(You can do this here with \"dojo restart -N\")")

    # Submit the flag to the current challenge.
    print(f"Submitting the flag: {args.flag}")
    challenge = get_current_challenge()
    response = requests.post(
        f"{DOJO_API}/dojos/{challenge["dojo"]}/{challenge["module"]}/{challenge["challenge"]}/solve",
        headers=HEADERS,
        json={
            "submission": args.flag
        },
        timeout = 5.0
    )
    if not response.ok and response.status_code != 400:
        sys.exit(f"Failed to submit the flag ({response.status_code}).")
    result = response.json()

    # Print if the flag was correct.
    if result["success"]:
        print("Successfully solved the challenge!"
              if result["status"] == "solved" else
              "Challenge has already been solved!")
        sys.exit(0)
    else:
        sys.exit("Incorrect flag.")

def start_challenge(dojo:str, module:str, challenge:str, privileged:bool):
    response = requests.post(
        f"{DOJO_API}/docker",
        headers=HEADERS,
        json={
            "dojo": dojo,
            "module": module,
            "challenge": challenge,
            "practice": privileged
        },
        timeout=5.0
    )

    # How did we get here?
    result = response.json()
    if not (result["success"]):
        sys.exit(result["error"])
    print("Started challenge.")
    sys.exit(0)

def restart(args : argparse.Namespace):
    """
    Calls the START integration api configured to
    use the current challenge.
    """
    challenge = get_current_challenge()
    if args.privileged:
        privileged = True
    elif args.normal:
        privileged = False
    else:
        privileged = bool(challenge["practice"])
    start_challenge(challenge["dojo"], challenge["module"], challenge["challenge"], privileged)

def parse_dojo_path(path:str) -> dict[Any, Any]:
    """
    Parses a dojo path.
    """
    if len(path) == 0:
        raise Exception("Dojo path cannot be empty.")

    # Parse as an absolute path.
    if path[0] == "/":
        path = path.removesuffix("/")
        components = path.split("/")
        match len(components):
            case 2:
                return {"dojo": components[1], "module": None, "challenge": None}
            case 3:
                return {"dojo": components[1], "module": components[2], "challenge": None}
            case 4:
                return {"dojo": components[1], "module": components[2], "challenge": components[3]}
            case _:
                raise Exception("An absolute dojo path can have between one and three levels.")
    # Parse as relative path (to current challenge).
    else:
        challenge = get_current_challenge()
        components = path.split("/")
        match len(components):
            case 1:
                return {"dojo": challenge["dojo"], "module": challenge["module"], "challenge": components[0]}
            case 2:
                return {"dojo": challenge["dojo"], "module": components[0], "challenge": components[1]}
            case 3:
                return {"dojo": components[0], "module": components[1], "challenge": components[2]}
            case _:
                raise Exception("A relative dojo path can have between one and three levels.")

def start(args : argparse.Namespace):
    """
    Calls the START integration api configured to
    start a new challenge.
    """

    # Determine what challenge to start.
    try:
        path = parse_dojo_path(args.challenge)
        if (None in path.values()):
            raise Exception("Absolute paths must be complete for starting challenges.")
        start_challenge(path["dojo"], path["module"], path["challenge"], bool(args.privileged))
    except Exception as e:
        sys.exit(f"Incorrect path format, see \"dojo start -h\" for more information.\n{str(e)}")

def list_dojos(types: list[str], use_expanded_format: bool):
    response = requests.get(
        f"{DOJO_API}/dojos",
        headers=HEADERS,
        timeout=5.0,
    )
    if not response.ok or not response.json().get("success", False):
        sys.exit("Unable to get dojo data.")
    dojos = response.json().get("dojos")
    dojos_categorized = {}
    for dojo in dojos:
        if not dojo.get("type", "") in types:
            continue
        dojos_categorized.setdefault(dojo.get("type"), []).append(dojo)

    if not use_expanded_format:
        for dojo_list in dojos_categorized.values():
            for dojo in dojo_list:
                print(dojo.get("id"), end=" ")
        print("")
        sys.exit(0)

    type_names = {
        "welcome": "Welcome",
        "topic": "Official",
        "public": "Community",
        "course": "Course"
    }
    for type in types:
        dojo_list = dojos_categorized.get(type, [])
        print(f"{type_names.get(type, type)}: {len(dojo_list)}")
        if (len(dojo_list) == 0):
            print("")
            continue
        print(f"{"Modules":<10}{"Challenges":<15}id (name)")
        for dojo in dojo_list:
            print(f"{dojo.get("modules_count"):<10}{dojo.get("challenges_count"):<15}{dojo.get("id")} ({dojo.get("name")})")
        print("")

def list_modules(dojo: str, use_expanded_format: bool):
    response = requests.get(
        f"{DOJO_API}/dojos/{dojo}/modules",
        headers=HEADERS,
        timeout=5.0,
    )
    if not response.ok or not response.json().get("success", False):
        sys.exit(f"Unable to get module data for dojo {dojo}.")
    modules = response.json().get("modules")

    if not use_expanded_format:
        for module in modules:
            print(module.get("id"), end=" ")
        print("")
        sys.exit(0)

    print(f"Dojo: {dojo}")
    print("")
    print(f"Total: {len(modules)}")
    print(f"{"Challenges":<15}id (name)")
    for module in modules:
        print(f"{len(module.get("challenges")):<15}{module.get("id")} ({module.get("name")})")

def list_challenges(dojo:str, t_module:str, use_expanded_format: bool):
    response = requests.get(
        f"{DOJO_API}/dojos/{dojo}/modules",
        headers=HEADERS,
        timeout=5.0,
    )
    if not response.ok or not response.json().get("success", False):
        sys.exit(f"Unable to get module data for dojo {dojo}.")
    modules = response.json().get("modules")
    module = None
    for candidate in modules:
        if candidate.get("id") == t_module:
            module = candidate
            break
    if not module:
        sys.exit(f"Dojo {dojo} does not have a module {t_module}.")

    if not use_expanded_format:
        for challenge in module.get("challenges"):
            print(challenge.get("id"), end=" ")
        print("")
        sys.exit(0)

    print(f"Dojo: {dojo}")
    print(f"Module: {t_module}")
    print("")
    print(f"id (name)")
    for challenge in module.get("challenges"):
        print(f"{challenge.get("id")} ({challenge.get("name")})")

def tui(args: argparse.Namespace):
    """
    Launches the challenge browser TUI. Exits 0 if a challenge was started.
    """
    from tui import run_challenge_tui
    try:
        started = run_challenge_tui()
    except RuntimeError as e:
        sys.exit(str(e))
    if started:
        print("Challenge started. Your session will reconnect to the new workspace.")
        sys.exit(0)
    sys.exit(1)

def list(args: argparse.Namespace):
    """
    Lists out dojos, modules, or challenges depending on path.
    """
    if not args.path:
        current = get_current_challenge()
        list_challenges(current.get("dojo"), current.get("module"), args.l)
    elif re.match(r"^/$", args.path):
        types = []
        if args.welcome or args.all:
            types.append("welcome")
        if args.official or args.all:
            types.append("topic")
        if args.community or args.all:
            types.append("public")
        if args.course or args.all:
            types.append("course")
        if len(types) == 0:
            types = ["welcome", "topic"] # default types
        list_dojos(types, args.l)
    elif re.match(r"^/[a-z0-9-~]{1,128}$", args.path):
        dojo = args.path[1:]
        list_modules(dojo, args.l)
    elif re.match(r"^/[a-z0-9-~]{1,128}/[a-z0-9-]{1,32}$", args.path):
        list_challenges(args.path.split("/")[1], args.path.split("/")[2], args.l)
    else:
        sys.exit("Dojo path must match one of \"/\", \"/<dojo>\", or \"/<dojo>/<module>\".")

def next_challenge(args: argparse.Namespace):
    """
    Goes to the next challenge in the module.
    """
    current = get_current_challenge()
    dojo = current.get("dojo")
    module = current.get("module")
    challenge = current.get("challenge")
    if not dojo or not module or not challenge:
        sys.exit("No active challenge found")

    response = requests.get(
        f"{DOJO_API}/dojos/{dojo}/modules/",
        headers = HEADERS,
        timeout = 5,
    )
    if not response.ok or not response.json().get("success", False):
        sys.exit(f"Unable to get modules for dojo {dojo}.")

    modules = response.json().get("modules", [])
    target_module = next((m for m in modules if m.get("id") == module), None)
    if not target_module:
        sys.exit(f"Dojo {dojo} does not have a module {module}.")

    challenges = [c["id"] for c in target_module.get("challenges", [])]
    try:
        index = challenges.index(challenge)
    except ValueError:
        sys.exit(f"Current challenge '{challenge}' not found in module '{module}'.")

    if (index + 1) >= len(challenges):
        print("You have reached the end of this module!")
        sys.exit(0)

    if getattr(args, "privileged", False):
        privileged = True
    elif getattr(args, "normal", False):
        privileged = False
    else:
        privileged = bool(current.get("practice", False))

    start_challenge(dojo, module, challenges[index + 1], privileged)


def main():
    parser = argparse.ArgumentParser(
        prog="dojo",
        description="Command-line application for interacting with the dojo from inside of the challenge environment.",
    )
    subparsers = parser.add_subparsers(dest="command", help="Dojo command to execute, not case sensitive.")
    subparsers.add_parser(name="whoami", help="Prints information about the current user (you!).")
    subparsers.add_parser(name="llm-usage", help="Show your managed LLM spend and token usage.")
    submit_parser = subparsers.add_parser(
        name="submit",
        help="Makes a submission attempt for the current running challenge."
    )
    submit_parser.add_argument(
        "flag",
        help="Flag to submit.",
        type=str
    )
    restart_parser = subparsers.add_parser(
        name="restart",
        help="Restart the current challenge. Restarts in the current mode by default."
    )
    restart_parser.add_argument(
        "--privileged",
        "--practice",
        "-P",
        action="store_true", # By default, do not switch to privileged.
        help="Restart in privileged mode."
    )
    restart_parser.add_argument(
        "--normal",
        "-N",
        action="store_true", # By default, do not switch to normal.
        help="Restart in normal mode."
    )
    start_parser = subparsers.add_parser(
        name="start",
        help="Start a new challenge. Restarts in normal mode by default."
    )
    start_parser.add_argument(
        "--privileged",
        "--practice",
        "-P",
        action="store_true", # By default, do not start in privileged mode.
        help="Start challenge in privileged mode."
    )
    start_parser.add_argument(
        "challenge",
        help="Challenge to start. Can be <challenge> or /<dojo>/<module>/<challenge>.",
        type=str
    )
    list_parser = subparsers.add_parser(
        name="list",
        help="List dojos, modules, or challenges using a dojo path."
    )
    list_parser.add_argument(
        "--official",
        "-O",
        action="store_true",
        help="Show official (non-course) dojos." # Internally, topic dojos
    )
    list_parser.add_argument(
        "--welcome",
        "-W",
        action="store_true",
        help="Show welcome dojos."
    )
    list_parser.add_argument(
        "--course",
        "-E",#education
        action="store_true",
        help="Show course dojos."
    )
    list_parser.add_argument(
        "--community",
        "-C",
        action="store_true",
        help="Show community dojos."
    )
    list_parser.add_argument(
        "--all",
        "-a",
        "-A",
        action="store_true",
        help="Show all dojos (shorthand for -OWEC)"
    )
    list_parser.add_argument(
        "-l",
        action="store_true",
        help="Show extended list information."
    )
    list_parser.add_argument(
        "path",
        help="Dojo path. Can be /, /<dojo>, or /<dojo>/<module>.",
        nargs="?",
        type=str
    )
    subparsers.add_parser(
        name="tui",
        aliases=["browse"],
        help="Browse and start challenges interactively."
    )
    next_parser = subparsers.add_parser(
        name="next",
        help="Start the next challenge in the current module. Uses the current mode by default."
    )
    next_parser.add_argument(
        "--privileged",
        "--practice",
        "-P",
        action="store_true",
        help="Start next challenge in privileged mode."
    )
    next_parser.add_argument(
        "--normal",
        "-N",
        action="store_true",
        help="Start next challenge in normal mode."
    )
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)
    if args.command.lower() in ("tui", "browse"):
        return tui(args)
    if not DOJO_AUTH_TOKEN:
        sys.exit("Missing DOJO_AUTH_TOKEN.")
    if args.command.lower() == "whoami":
        return whoami()
    if args.command.lower() == "llm-usage":
        return llm_usage()
    if args.command.lower() == "submit":
        return solve(args)
    if args.command.lower() == "restart":
        return restart(args)
    if args.command.lower() == "start":
        return start(args)
    if args.command.lower() == "list":
        return list(args)
    if args.command.lower() == "next":
        return next_challenge(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
