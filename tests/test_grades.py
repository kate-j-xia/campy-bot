from googlesheets.theeds import parse_completions, parse_grades

ROSTER = [["Kim", "Alex", "Alex"], ["Lee", "Sam", "Sam"]]


def test_completed_items_earn_points():
    grades = parse_grades(ROSTER)
    parse_completions(grades, [["Alex", "Seed", "Complete", "Complete", "Incomplete", None, "Complete"]])
    assert grades["alex"].total == 50
    assert grades["alex"].grade == 50 / 160 * 100
    assert grades["sam"].total == 0

