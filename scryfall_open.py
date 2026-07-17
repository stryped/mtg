import argparse
import csv
import re
import webbrowser
from urllib.parse import urlencode


SCRYFALL_SEARCH_URL = "https://scryfall.com/search"


SECTION_HEADERS = {
    "commander",
    "deck",
    "mainboard",
    "sideboard",
    "maybeboard",
    "considering",
    "lands",
    "creatures",
    "artifacts",
    "instants",
    "sorceries",
    "enchantments",
    "planeswalkers",
}


def split_card_entries(line: str) -> list[str]:
    """
    Splits a line into card entries.

    Rule:
      - If a card name contains a comma, wrap it in double quotes.
      - Any comma outside double quotes is treated as a delimiter.

    Examples:
      Sol Ring, Arcane Signet
        -> ["Sol Ring", "Arcane Signet"]

      Sol Ring, "Etali, Primal Storm"
        -> ["Sol Ring", "Etali, Primal Storm"]

      Etali, Primal Storm
        -> ["Etali", "Primal Storm"]
    """
    line = line.strip()

    if not line:
        return []

    # csv.reader already does exactly what we want:
    # commas split entries unless the comma is inside double quotes.
    return next(csv.reader([line], skipinitialspace=True))


def clean_card_entry(entry: str) -> str | None:
    """
    Converts common decklist entries like:
      1 Sol Ring
      1x Sol Ring
      SB: 1 Sol Ring
      Sol Ring
    into:
      Sol Ring
    """
    entry = entry.strip()

    if not entry:
        return None

    # Ignore common section headers
    if entry.lower().rstrip(":") in SECTION_HEADERS:
        return None

    # Remove "SB:" prefix
    entry = re.sub(r"^SB:\s*", "", entry, flags=re.IGNORECASE)

    # Remove leading quantity: "1 Sol Ring", "1x Sol Ring"
    entry = re.sub(r"^\d+\s*x?\s+", "", entry, flags=re.IGNORECASE)

    # Remove set/collector info like "(CMM) 123" at end
    entry = re.sub(r"\s+\([A-Z0-9]{2,5}\)\s+\S+\s*$", "", entry)

    # Remove trailing comments after #
    entry = entry.split("#", 1)[0].strip()

    return entry or None


def parse_card_file(file_path: str) -> list[str]:
    """
    Supports:
      - one card per line
      - comma-delimited lists
      - mixed formats
      - quoted card names containing commas
    """
    card_names = []

    with open(file_path, "r", encoding="utf-8", newline="") as f:
        for line in f:
            line = line.strip()

            if not line:
                continue

            entries = split_card_entries(line)

            for entry in entries:
                cleaned = clean_card_entry(entry)
                if cleaned:
                    card_names.append(cleaned)

    # Deduplicate while preserving order
    return list(dict.fromkeys(card_names))


def build_query(card_names: list[str], exact: bool = False) -> str:
    if exact:
        # Scryfall exact-name syntax: !"Sol Ring"
        parts = [f'!"{name}"' for name in card_names]
    else:
        # Requested syntax: name:"Sol Ring"
        parts = [f'name:"{name}"' for name in card_names]

    return " OR ".join(parts)


def build_url(query: str) -> str:
    params = {
        "q": query,
        "unique": "cards",
        "as": "grid",
        "order": "name",
    }
    return f"{SCRYFALL_SEARCH_URL}?{urlencode(params)}"


def chunk_cards(
    card_names: list[str],
    exact: bool,
    max_url_length: int = 1800,
) -> list[list[str]]:
    """
    Splits into multiple Scryfall URLs if the query gets too long.
    """
    chunks = []
    current = []

    for name in card_names:
        test_chunk = current + [name]
        test_url = build_url(build_query(test_chunk, exact=exact))

        if current and len(test_url) > max_url_length:
            chunks.append(current)
            current = [name]
        else:
            current = test_chunk

    if current:
        chunks.append(current)

    return chunks


def main():
    parser = argparse.ArgumentParser(
        description="Open a Scryfall search for a list of Magic card names."
    )
    parser.add_argument(
        "file",
        help="Text file with card names, either one per line or comma-delimited.",
    )
    parser.add_argument(
        "--exact",
        action="store_true",
        help='Use exact Scryfall name syntax: !"Card Name" instead of name:"Card Name".',
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Print URLs instead of opening them.",
    )

    args = parser.parse_args()

    card_names = parse_card_file(args.file)

    if not card_names:
        print("No card names found.")
        return

    chunks = chunk_cards(card_names, exact=args.exact)

    for i, chunk in enumerate(chunks, start=1):
        query = build_query(chunk, exact=args.exact)
        url = build_url(query)

        print(f"\n--- Scryfall URL {i}/{len(chunks)} ---")
        print(url)

        if not args.no_open:
            webbrowser.open(url)

    print(f"\nProcessed {len(card_names)} unique card names.")

    if len(chunks) > 1:
        print(f"Opened {len(chunks)} Scryfall searches because the full URL was too long.")


if __name__ == "__main__":
    main()