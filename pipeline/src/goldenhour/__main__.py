"""python -m goldenhour <step> <place> [--engine own|reference]

Steps, in order:
    fetch      download roads + hospitals from OpenStreetMap (network)
    prepare    raw GraphML -> data/processed/<place>_graph.npz
    hospitals  create/refresh hospitals/<place>.csv (keeps reviewed rows)
    solve      drive times + best new hospital
    export     write web/public/data/<place>/ for the renderer
    build      prepare + solve + export (needs the hospital CSV)
"""
import argparse


def main() -> None:
    ap = argparse.ArgumentParser(prog="goldenhour", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["fetch", "prepare", "hospitals", "solve", "export", "build"])
    ap.add_argument("place")
    ap.add_argument("--engine", default="own", choices=["own", "reference"])
    a = ap.parse_args()

    if a.step == "fetch":
        from .fetch import fetch
        fetch(a.place)
    elif a.step == "prepare":
        from .prepare import prepare
        prepare(a.place)
    elif a.step == "hospitals":
        from .hospitals import seed
        seed(a.place)
    elif a.step == "solve":
        from .solve import solve
        solve(a.place, a.engine)
    elif a.step == "export":
        from .export import export
        export(a.place, a.engine)
    elif a.step == "build":
        from .export import export
        from .prepare import prepare
        from .solve import solve
        prepare(a.place)
        solve(a.place, a.engine)
        export(a.place, a.engine)


if __name__ == "__main__":
    main()
