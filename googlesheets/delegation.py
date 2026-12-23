import bisect
import hashlib
import re

from . import utils
from . import constants as const
from .theeds import GRADES_RANGE_NAME
import config

# more tokens per writer spreads each writer more evenly around the ring
TOKENS_PER_WRITER = 8

def get_token(key: str) -> int:
    return int(hashlib.md5(key.encode()).hexdigest(), 16)

def build_ring(writers: list) -> list:
    """
        Gives each writer several tokens on a ring, like nodes in Cassandra
    """
    return sorted((get_token(f"{writer}-{i}"), writer) for writer in writers for i in range(TOKENS_PER_WRITER))

def pick_writer(ring: list, story: str, loads: dict) -> str:
    """
        Walks the ring from the story's token to the first writer with the fewest unfinished stories
    """
    fewest = min(loads.values())
    start = bisect.bisect(ring, (get_token(story),))
    for _, writer in ring[start:] + ring[:start]:
        if loads[writer] == fewest:
            return writer

def is_finished(row: list) -> bool:
    first = config.SEED_BASE_COLUMN + config.SEED_INCOMP_COL_START
    last = config.SEED_BASE_COLUMN + config.SEED_INCOMP_COL_END
    statuses = row[first:last + 1]
    return len(statuses) == last + 1 - first and all(s == const.COMPLETION_STATUS_COMPLETE for s in statuses)

def assign_stories() -> dict:
    """
        Gives every story without a writer to someone and saves the names on the Seed sheet.
        Returns the new stories for each writer.
    """
    names = {}
    for row in utils.get_sheet_values(config.GRADES_SHEET_ID, GRADES_RANGE_NAME):
        if row[0] and row[0].lower() != 'writer' and row[2]:
            names[utils.get_writer_name(row[2]).strip()] = row[2].strip()
    if not names:
        raise ValueError("no writers found on the grade sheet")

    loads = dict.fromkeys(names, 0)
    unassigned = []
    tab, _, cells = config.SEED_RANGE_NAME.rpartition("!")
    first_row = int(re.search(r"\d+", cells).group())
    for index, row in enumerate(utils.get_sheet_values(config.SEED_SHEET_ID, config.SEED_RANGE_NAME), start=first_row):
        if len(row) < 3 or not row[1]:
            continue
        writer = utils.get_writer_name(row[2]).strip()
        if not writer:
            unassigned.append((index, row))
        elif writer in loads and not is_finished(row):
            loads[writer] += 1

    ring = build_ring(list(names))
    assigned = {}
    updates = {}
    for index, row in unassigned:
        writer = pick_writer(ring, f"{row[0]} {row[1]}", loads)
        loads[writer] += 1
        assigned.setdefault(writer, []).append(f"{row[0] or ''} story _{row[1]}_".strip())
        updates[f"{tab}!C{index}" if tab else f"C{index}"] = names[writer]

    if updates:
        utils.update_cells(config.SEED_SHEET_ID, updates)
    print(f'assign_stories(): assigned {len(updates)} stories to {len(assigned)} writers')
    return assigned
