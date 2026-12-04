"""ScoutIQ ETL command-line entry point. Run from the repository root."""
import argparse
from getpass import getpass
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["download", "clean", "verify", "load", "all"], default="all",
                        help="all = download + clean, plus a database action only if explicitly requested")
    parser.add_argument("--dbname", help="Explicit target database for verify/load")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--user", default="postgres")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--verify-db", action="store_true", help="Read-only reconciliation after all stages")
    action.add_argument("--load-db", action="store_true", help="Load only into empty project tables after all stages")
    args = parser.parse_args()
    if args.stage != "all" and (args.verify_db or args.load_db):
        parser.error("--verify-db and --load-db are for --stage all only")
    verify = args.stage == "verify" or args.verify_db
    load = args.stage == "load" or args.load_db
    if (verify or load) and not args.dbname:
        parser.error("Database actions require an explicit --dbname")
    if not __debug__:
        parser.error("Do not run with Python -O: validation checks must remain enabled")
    raw = ROOT / "data" / "raw"
    output = ROOT / "data" / "processed" / "openplay_v0_1_0"
    if args.stage in {"download", "all"}:
        from src.pipeline.download import download_data
        download_data(raw)
    if args.stage in {"clean", "all"}:
        from src.pipeline.clean import clean_data
        clean_data(raw, output)
    if verify or load:
        import psycopg
        from src.pipeline.database import read_frames, verify_database, load_database
        schema = ROOT / "sql" / "01_create_schema.sql"
        if load and not schema.is_file():
            raise FileNotFoundError(schema)
        print(f"Database target: {args.user}@{args.host}:{args.port}/{args.dbname}")
        frames = read_frames(output)
        password = os.environ.get("PGPASSWORD") or getpass("PostgreSQL password: ")
        with psycopg.connect(host=args.host, port=args.port, dbname=args.dbname,
                             user=args.user, password=password, connect_timeout=10) as conn:
            if verify:
                verify_database(conn, frames)
            else:
                load_database(conn, frames, schema)
    print("Pipeline stage completed successfully.")


if __name__ == "__main__":
    main()
