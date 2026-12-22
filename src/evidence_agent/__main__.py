import sys

from . import EvidenceAgent, EvidenceRecord


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "mcp":
        from .mcp_server import main as mcp_main
        return mcp_main(argv[1:])
    recs = [EvidenceRecord("E1", "Fictional harbor report",
                           "The fictional harbor counted 42 boats in June.")]
    print(EvidenceAgent(recs).answer(
        "How many boats did the fictional harbor count in June?"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
