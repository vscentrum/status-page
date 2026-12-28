import datetime
import markdown


NONE_DATE = datetime.datetime.fromisoformat('2030-01-01 00:00:00')
NONE_DATE_STR = 'Unknown'
HEADER_NAMES = {
    'level': '<a href="#impact-levels">Impact level</a>',
}
# labels inside the rows of the overview page, which can't contain links
CELL_LABELS = {
    'level': 'Impact level',
}
DETAIL_FIELDS = {
    'start_date': 'Start',
    'end_date': 'End',
    'updated': 'Updated',
    'type': 'Type',
}

def select_relevant_incidents(incidents, date=None):
    if date is None:
        date = datetime.datetime.now()
    return incidents[incidents.end_date > date].copy()

def select_planned_maintenance(incidents, date=None):
    if date is None:
        date = datetime.datetime.now()
    return incidents[incidents.start_date > date].copy()

def select_current_incidents(incidents, date=None):
    if date is None:
        date = datetime.datetime.now()
    incidents['end_date'] = incidents['end_date'].fillna(NONE_DATE)
    return incidents[(incidents.start_date <= date) & (date <= incidents.end_date)].copy()

def format_date(date):
    return date.strftime('%Y-%m-%d %H:%M') if date < NONE_DATE else NONE_DATE_STR

def format_name(tech_name):
    return tech_name.replace('_', ' ').title()

def format_headers(df, header_names=None):
    if header_names is None:
        header_names = HEADER_NAMES
    df.columns = [header_names.get(column, format_name(column)) for column in df.columns]

def format_level(level):
    return f'<span class="level level-{level}">{level}</span>'

def add_href(input_df, prefix=''):
    if len(input_df) > 0:
        df = input_df.copy()
        df['href'] = prefix + df['affected'] + '.html#' + df['id']
        df['title'] = '<a href="' + df['href'] + '">' + df['title'] + '</a>'
        return df
    else:
        return input_df

def display_affected(input_df, display_names):
    '''Replace the names of the affected domains by their display names.'''
    df = input_df.copy()
    df['affected'] = df['affected'].map(lambda name: display_names.get(name, name))
    return df

def dataframe_to_html_table(input_df, alt_text, header_names=None):
    if len(input_df) > 0:
        df = input_df.copy()
        df['end_date'] = df['end_date'].apply(format_date)
        if len(df) == 0:
            return alt_text
        sort_fields = ['end_date']
        if 'start_date' in df.columns:
            sort_fields.append('start_date')
        df = df.sort_values(sort_fields, kind='stable')
        if 'start_date' in df.columns:
            df['start_date'] = df['start_date'].apply(format_date)
        if 'level' in df.columns:
            df['level'] = df['level'].apply(format_level)
        format_headers(df, header_names)
        return df.to_html(index=False, escape=False)
    else:
        return alt_text

def sorted_incidents(input_df):
    '''Yield the incidents sorted by date, with the fields used in templates.'''
    df = input_df.copy()
    df['end_date'] = df['end_date'].apply(format_date)
    for _, row in df.sort_values(['end_date', 'start_date'], kind='stable').iterrows():
        row['start_date'] = format_date(row['start_date'])
        row['description'] = markdown.markdown(row['content'])
        row['type'] = 'Planned' if row['planned'] else 'Unplanned'
        yield row

def dataframe_to_html_text(input_df, template, alt_text):
    if len(input_df) == 0:
        return alt_text
    return '\n\n'.join(template.format(**row) for row in sorted_incidents(input_df))

def dataframe_to_html_details(input_df, columns, template, alt_text, display_names):
    '''List of incidents that looks like a table with the given columns, in which
    each row can be expanded to show the details of the incident. Dates and type
    are only repeated in the details if they are not one of the columns.'''
    if len(input_df) == 0:
        return alt_text
    header = '\n'.join(
        f'<span class="cell cell-{column}">{HEADER_NAMES.get(column, format_name(column))}</span>'
        for column in columns)
    rows = [f'<div class="incident-columns">\n{header}\n</div>']
    for row in sorted_incidents(input_df):
        href = f'{row["affected"]}.html#{row["id"]}'
        row['affected'] = display_names.get(row['affected'], row['affected'])
        values = {**row, 'level': format_level(row['level'])}
        cells = '\n'.join(
            f'<span class="cell cell-{column}"><span class="cell-label">'
            f'{CELL_LABELS.get(column, format_name(column))}<span class="visually-hidden">:</span> </span>'
            f'{values[column]}</span>'
            for column in columns)
        meta = '\n'.join(
            f'<div><dt>{label}</dt><dd>{values[field]}</dd></div>'
            for field, label in DETAIL_FIELDS.items() if field not in columns)
        rows.append(template.format(cells=cells, meta=meta, href=href,
                                    affected=row['affected'], description=row['description']))
    return '\n'.join(rows)

def read_template(template_path):
    with open(template_path, 'r') as file:
        return file.read()

def process_template(file_path, build_path, variables):
    tmpl = read_template(file_path)
    with open(build_path, 'w') as out_file:
        print(tmpl.format(**variables), file=out_file)        
