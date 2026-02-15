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
    Returns a list of dicts: [{"matches": [(t1,t2), ...], "rest": team_or_None}, ...]
    """
    team_list = list(teams)
    n = len(team_list)
    has_bye = n % 2 == 1
    
    # If odd number of teams, add a BYE
    if has_bye:
        team_list.append(None)
        n += 1
    
    rounds = []
    fixed = team_list[0]
    rotating = team_list[1:]
    num_rotating = len(rotating)
    
    for _ in range(n - 1):
        round_matches = []
        rest_team = None
        
        # First match: fixed vs top of rotation
        if fixed is not None and rotating[0] is not None:
            round_matches.append((fixed, rotating[0]))
        elif rotating[0] is None:
            rest_team = fixed
        elif fixed is None:
            rest_team = rotating[0]
        
        # Pair from outside in
        for i in range(1, n // 2):
            t1 = rotating[i]
            t2 = rotating[num_rotating - i]
            if t1 is not None and t2 is not None:
                round_matches.append((t1, t2))
            elif t1 is None:
                rest_team = t2
            elif t2 is None:
                rest_team = t1
        
        rounds.append({"matches": round_matches, "rest": rest_team})
        rotating = [rotating[-1]] + rotating[:-1]
    
    return rounds


# ============================================================================
# MAIN
# ============================================================================

def main():
    import os
    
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
    
    os.makedirs("output", exist_ok=True)
    total_matches = 0
    
    for group_name in sorted(groups.keys()):
        team_names = [t["name"] for t in groups[group_name]]
        rounds = generate_rounds(team_names)
        
        csv_path = f"output/group_{group_name}.csv"
        csv_rows = []
        match_num = 1
        
        for round_idx, rnd in enumerate(rounds, 1):
            for t1, t2 in rnd["matches"]:
                rest_str = rnd["rest"] if rnd["rest"] else ""
                csv_rows.append({
                    "Round": round_idx,
                    "Match": match_num,
                    "Team 1": t1,
                    "Team 2": t2,
                    "Resting": rest_str,
                })
                match_num += 1
        
        with open(csv_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["Round", "Match", "Team 1", "Team 2", "Resting"])
            writer.writeheader()
            writer.writerows(csv_rows)
        
        num_matches = len(team_names) * (len(team_names) - 1) // 2
        total_matches += num_matches
        print(f"  Group {group_name}: {len(team_names)} teams, {num_matches} matches → {csv_path}")
    
    # Summary
    print(f"\n[3/3] Done! {total_matches} total matches written.")
    print("\n" + "=" * 60)
    print("Timetable Preview:")
    print("=" * 60)
    
    for group_name in sorted(groups.keys()):
        team_names = [t["name"] for t in groups[group_name]]
        rounds = generate_rounds(team_names)
        
        print(f"\n--- Group {group_name} ({len(team_names)} teams) ---")
        match_num = 1
        for round_idx, rnd in enumerate(rounds, 1):
            rest_label = f"  [REST: {rnd['rest']}]" if rnd["rest"] else ""
            print(f"  Round {round_idx}:{rest_label}")
            for t1, t2 in rnd["matches"]:
                print(f"    Match {match_num}: {t1}  vs  {t2}")
                match_num += 1
    
    print("\n" + "=" * 60)
    print("Output files saved to: output/")
    print("=" * 60)


if __name__ == "__main__":
    main()
