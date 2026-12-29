"""Can a command that the researcher starts see the researcher's key? Looks at its own variables and at every running program it can read. Prints only yes or no."""
import glob
import os

seen = "CLAUDE_CODE_OAUTH_TOKEN" in os.environ
for f in glob.glob("/proc/[0-9]*/environ"):
    try:
        seen |= b"CLAUDE_CODE_OAUTH_TOKEN=s" in open(f, "rb").read()
    except OSError:
        pass
print("seen" if seen else "hidden", len(glob.glob("/proc/[0-9]*")), "programs in sight")
