from googleapiclient.discovery import build

from .gauth import authenticate

def get_sheet():
    """
        returns the Google Sheet object handler
    """
    return build("sheets", "v4", credentials=authenticate()).spreadsheets()

def get_sheet_values(sheet_id: str, range_name: str) -> list:
    """
        get a single sheet values based on the given sheetID and range name
    """
    result = get_sheet().values().get(spreadsheetId=sheet_id, range=range_name).execute()
    values = result.get("values", [])
    if not values:
        print("No data found.")
        return []

    # Google Sheets leaves out empty cells at the end of a row, so fill them with None
    width = max(len(row) for row in values)
    results = [[cell or None for cell in row] + [None] * (width - len(row)) for row in values]
    print(f"get_sheet_values(): got {len(results)} rows")
    return results

def update_values(sheet_id, range_name, value_input_option, values):
    """
        Update the sheet values for the given range
    """
    return get_sheet().values().update(
        spreadsheetId=sheet_id,
        range=range_name,
        valueInputOption=value_input_option,
        body={"values": values},
    ).execute()

def update_cells(sheet_id: str, cells: dict):
    """
        Update several single cells in one request, so they are all saved or none are
    """
    return get_sheet().values().batchUpdate(
        spreadsheetId=sheet_id,
        body={
            "valueInputOption": "RAW",
            "data": [{"range": cell, "values": [[value]]} for cell, value in cells.items()],
        },
    ).execute()

def get_writer_name(name_str: str) -> str:
    if name_str is None:
        return ""
    return name_str.lower()
