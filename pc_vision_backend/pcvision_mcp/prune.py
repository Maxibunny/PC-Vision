"""Maintenance: python -m pcvision_mcp.prune --days 7

Deletes only expired UUID-indexed MCP records in the configured private store.
Never touches Android history or Django batch job files.
"""
import argparse
from .storage import MCPImageStore


def main():
    parser = argparse.ArgumentParser(description="Delete expired MCP demo images")
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args()
    if not 1 <= args.days <= 365:
        parser.error("--days must be within 1..365")
    print(f"Deleted MCP image records: {MCPImageStore().prune_older_than(args.days * 86400)}")


if __name__ == "__main__":
    main()
