"""A tiny demo app. INTENTIONALLY VULNERABLE: teaching use only, never deploy.

Usage:
    python app.py greet <name>     say hello to <name>
    python app.py banner           print the welcome banner
    python app.py shout <text>     upper-case some text
"""

import os
import sys


def greet(name):
    return os.system("echo Hello " + name)


def banner():
    return os.system("echo Welcome to the demo app")


def shout(text):
    return text.upper() + "!"


def main(argv):
    if len(argv) >= 2 and argv[0] == "greet":
        return greet(argv[1])
    if argv and argv[0] == "banner":
        return banner()
    if len(argv) >= 2 and argv[0] == "shout":
        print(shout(argv[1]))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
