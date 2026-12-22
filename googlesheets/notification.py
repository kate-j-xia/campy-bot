from . import utils
from . import constants as const
import config

STATUS_INCOMPLETE = "Incomplete"
STATUS_COMPLETE = "Complete"

def update_incompletes(incompletes: dict, writer: str, value: str):
    if writer not in incompletes:
        incompletes[writer] = []
    else:
        incompletes[writer].append(", ")

    incompletes[writer].append(value)
    
def check_seed_incompletes(incompletes: dict, values: list, which_column=0):
    if not values: #  or which_column >= len(values):
        return {}
    
    print(f'check_seed_incompletes(): requested for column {which_column}...')    
    for row in values:        
        if row and row[2] and row[2].lower() != 'writer':
            writer = utils.get_writer_name(row[2])
            column_name = const.NUMBER_TO_ASSIGNMENTS[which_column] + " for your " + row[0] # story category
            if row[1] is not None: # story name
                column_name += " story _" + row[1] + "_"           
            status = row[config.SEED_BASE_COLUMN + which_column]
            if status != STATUS_COMPLETE:
                if status is None:
                    status = STATUS_INCOMPLETE
                update_incompletes(incompletes, writer, column_name + " is " + str(status).lower())
                
    print(f'check_seed_incompletes(): Got {len(incompletes)} incompleted assignments.')

def get_incompleted(commands):
    """
        Get incompleted assignments on production sheets.
        Returns None if the requested assignment number is not valid.
    """
    try:
        which_column = int(commands[1]) if len(commands) > 1 else 0
    except ValueError:
        return None
    if which_column == 0: # check for all assignments
        columns = [inc.value for inc in const.Incompletes]
    elif config.SEED_INCOMP_COL_START <= which_column <= config.SEED_INCOMP_COL_END:
        columns = [which_column]
    else:
        return None

    incompletes = {}
    assignments = utils.get_sheet_values(config.SEED_SHEET_ID, config.SEED_RANGE_NAME)
    for column in columns:
        check_seed_incompletes(incompletes, assignments, column)
    print(f'get_incompleted(): got total {len(incompletes)} incompleted assignments...')
    return incompletes
