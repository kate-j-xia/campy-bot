from googlesheets.theeds import parse_completions, parse_grades, parse_uploads

ROSTER = [["Kim", "Alex", "Alex"], ["Lee", "Sam", "Sam"]]


def test_completed_items_earn_points():
    grades = parse_grades(ROSTER)
    parse_completions(grades, [["Alex", "Seed", "Complete", "Complete", "Incomplete", None, "Complete"]])
    assert grades["alex"].total == 50
    assert grades["alex"].grade == 50 / 90 * 100
    assert grades["sam"].total == 0



def test_perfect_work_scores_100():
    grades = parse_grades(ROSTER)
    parse_completions(grades, [["Alex", "Seed"] + ["Complete"] * 5])
    parse_uploads(grades, [["Alex", ""] + ["TRUE"] * 5])
    assert (grades["alex"].total, grades["alex"].grade) == (90, 100)


def test_one_missing_upload_item_earns_no_upload_points():
    grades = parse_grades(ROSTER)
    parse_uploads(grades, [["Alex", ""] + ["TRUE"] * 4 + ["FALSE"]])
    assert grades["alex"].total == 0
