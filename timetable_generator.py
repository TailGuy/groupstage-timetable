"""
Groupstage Timetable Generator
Reads teams from the Groupstage backend sheet, generates round-robin
matchups per group, and outputs to CSV.
"""

import csv
import itertools
from collections import defaultdict

import gspread
from google.oauth2.service_account import Credentials

# ============================================================================
# CONFIGURATION
# ============================================================================

SERVICE_ACCOUNT_FILE = "gen-lang-client-0890515948-9d584c688878.json"
SHEET_ID = "1_lLJHsz4tFLfDoeZw81U_-iA7U6VdkvCnVVwpg001jk"
SHEET_NAME = "[#1.1] Groupstage backend"
OUTPUT_CSV = "timetable.csv"

# ============================================================================
# ROUND-ROBIN SCHEDULING
# ============================================================================

def generate_rounds(teams):
    """
    Generate a balanced round-robin schedule.
    Uses the 'circle method' so teams don't play back-to-back when possible.
    Returns a list of rounds, each round being a list of (team1, team2) tuples.
    """
    team_list = list(teams)
    n = len(team_list)
    
    # If odd number of teams, add a BYE
    if n % 2 == 1:
        team_list.append(None)  # BYE
        n += 1
    
    rounds = []
    # Fix first team, rotate the rest
    fixed = team_list[0]
    rotating = team_list[1:]
    num_rotating = len(rotating)  # n - 1
    
    for _ in range(n - 1):
        round_matches = []
        # First match: fixed vs top of rotation
        if fixed is not None and rotating[0] is not None:
            round_matches.append((fixed, rotating[0]))
        
        # Pair from outside in: rotating[1] vs rotating[-1], rotating[2] vs rotating[-2], etc.
        for i in range(1, n // 2):
            t1 = rotating[i]
            t2 = rotating[num_rotating - i]
            if t1 is not None and t2 is not None:
                round_matches.append((t1, t2))
        
        rounds.append(round_matches)
        # Rotate: move last element to front
        rotating = [rotating[-1]] + rotating[:-1]
    
    return rounds


# ============================================================================
# MAIN
# ============================================================================

def main():
    print("=" * 60)
    print("Groupstage Timetable Generator")
    print("=" * 60)
    
    # Authenticate
    print("\n[1/3] Reading teams from sheet...")
    creds = Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE,
        scopes=["https://www.googleapis.com/auth/spreadsheets",
                "https://www.googleapis.com/auth/drive"]
    )
    gc = gspread.authorize(creds)
    ws = gc.open_by_key(SHEET_ID).worksheet(SHEET_NAME)
    rows = ws.get_all_values()
    
    # Parse teams into groups
    headers = rows[0]
    groups = defaultdict(list)
    for row in rows[1:]:
        name = row[0].strip()
        group = row[4].strip() if len(row) > 4 else ""
        if name and group:
            groups[group].append({
                "name": name,
                "short_name": row[1].strip() if len(row) > 1 else "",
                "logo": row[2].strip() if len(row) > 2 else "",
                "score": row[3].strip() if len(row) > 3 else "0",
            })
    
    print(f"  Found {sum(len(t) for t in groups.values())} teams in {len(groups)} groups")
    for g in sorted(groups.keys()):
        team_names = [t["name"] for t in groups[g]]
        print(f"  Group {g}: {', '.join(team_names)}")
    
    # Generate timetable
    print("\n[2/3] Generating round-robin timetable...")
    all_matches = []
    
    for group_name in sorted(groups.keys()):
        team_names = [t["name"] for t in groups[group_name]]
        rounds = generate_rounds(team_names)
        
        match_num = 1
        for round_idx, round_matches in enumerate(rounds, 1):
            for t1, t2 in round_matches:
                all_matches.append({
                    "Group": group_name,
                    "Round": round_idx,
                    "Match": match_num,
                    "Team 1": t1,
                    "Team 2": t2,
                })
                match_num += 1
        
        total = len(team_names) * (len(team_names) - 1) // 2
        print(f"  Group {group_name}: {len(team_names)} teams, {total} matches across {len(rounds)} rounds")
    
    # Write CSV
    print(f"\n[3/3] Writing to {OUTPUT_CSV}...")
    with open(OUTPUT_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["Group", "Round", "Match", "Team 1", "Team 2"])
        writer.writeheader()
        writer.writerows(all_matches)
    
    print(f"  Written {len(all_matches)} matches")
    
    # Summary
    print("\n" + "=" * 60)
    print("Timetable Preview:")
    print("=" * 60)
    current_group = None
    for m in all_matches:
        if m["Group"] != current_group:
            current_group = m["Group"]
            print(f"\n--- Group {current_group} ---")
        print(f"  Round {m['Round']}, Match {m['Match']}: {m['Team 1']}  vs  {m['Team 2']}")
    
    print("\n" + "=" * 60)
    print(f"Done! Output saved to: {OUTPUT_CSV}")
    print("=" * 60)


if __name__ == "__main__":
    main()
