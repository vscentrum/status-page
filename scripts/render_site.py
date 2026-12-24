#!/usr/bin/env python

import argparse
from config_reader import read_config
import datetime
from incident_parser import IncidentParser
from os import stat
from pathlib import Path
import shutil
import sys
import utils
from zoneinfo import ZoneInfo


def create_overview_page(current_incidents, planned_maintenance, config, generated_at):
    incident_tmpl = utils.read_template(config['template_dir'] / config['overview_incident_template_file'])
    current_list = utils.dataframe_to_html_details(current_incidents, config['current_overview_columns'], incident_tmpl,
                                                   config['no_news_message_incidents'], config['affected_display_names'])
    planned_list = utils.dataframe_to_html_details(planned_maintenance, config['planned_overview_columns'], incident_tmpl,
                                                   config['no_news_message_maintenance'], config['affected_display_names'])
    config['build_dir'].mkdir(exist_ok=True)
    utils.process_template(config['template_dir'] / 'index.html', config['build_dir'] / 'index.html',
                           {'overview_current': current_list,
                            'overview_planned': planned_list,
                            'generated_at_iso': generated_at.isoformat(),
                            'generated_at': generated_at.strftime('%Y-%m-%d %H:%M:%S %Z')})


def create_service_page(service, current_incidents, planned_maintenance, config, generated_at):
    service_name = config['affected_display_names'].get(service, utils.format_name(service))
    incident_tmpl = utils.read_template(config['template_dir'] / config['incident_template_file'])
    current_incidents_text = utils.dataframe_to_html_text(current_incidents, incident_tmpl, config['no_news_message_incidents'])
    planned_maintenance_text = utils.dataframe_to_html_text(planned_maintenance, incident_tmpl, config['no_news_message_maintenance'])
    utils.process_template(config['template_dir'] / config['service_template_file'], config['build_dir'] / f'{service}.html',
                           {'service_name': service_name,
                            'current_text': current_incidents_text,
                            'planned_text': planned_maintenance_text,
                            'generated_at_iso': generated_at.isoformat(),
                            'generated_at': generated_at.strftime('%Y-%m-%d %H:%M:%S %Z')})


def create_embed_page(service, current_incidents, planned_maintenance, config):
    '''Minimal page for a single service, without header, footer or impact
    levels, intended to be embedded in other sites. Sections without incidents
    are left out; without any incidents, a single message is shown. The
    data-incidents attribute of the main element holds the number of incidents
    shown, so embedding sites can hide the page when it is 0. It is rendered in
    the embed/ subdirectory, so links are relative to the parent directory.'''
    header_names = {'level': '<a href="../index.html#impact-levels">Impact level</a>'}
    section_tmpl = utils.read_template(config['template_dir'] / config['embed_section_template_file'])
    sections = []
    for section_id, heading, incidents, columns in (
            ('current', 'Current incidents', current_incidents, config['current_overview_columns']),
            ('planned', 'Planned maintenance', planned_maintenance, config['planned_overview_columns'])):
        if len(incidents) > 0:
            table = utils.dataframe_to_html_table(incidents[columns], '', header_names)
            sections.append(section_tmpl.format(section_id=section_id, heading=heading, table=table))
    service_name = config['affected_display_names'].get(service, utils.format_name(service))
    if not sections:
        message = config['embed_no_news_message'].format(service_name=service_name)
        sections.append(utils.read_template(config['template_dir'] / config['embed_no_news_template_file'])
                        .format(message=message))
    embed_dir = config['build_dir'] / 'embed'
    embed_dir.mkdir(parents=True, exist_ok=True)
    utils.process_template(config['template_dir'] / config['embed_template_file'], embed_dir / f'{service}.html',
                           {'service_name': service_name,
                            'incident_count': len(current_incidents) + len(planned_maintenance),
                            'sections': '\n'.join(sections)})


def copy_resources(config):
    for resource in config['resource_files']:
        resource_path = config['template_dir'] / resource
        if resource_path.is_file():
            shutil.copy(resource_path, config['build_dir'])
        elif resource_path.is_dir():
            shutil.copytree(resource_path, config['build_dir'] / resource, dirs_exist_ok=True)


def main():
    arg_parser = argparse.ArgumentParser(description='generate web site pages')
    arg_parser.add_argument('--now', help='fix datetime for debug and testing purposes')
    arg_parser.add_argument('--config', default='config/config.yml',
                            help="configuratin file to use")
    arg_parser.add_argument('--verbose', action='store_true',
                            help='verbose output for monitoring/debugging')
    options = arg_parser.parse_args()
    generated_at = datetime.datetime.now(ZoneInfo('Europe/Brussels')).replace(microsecond=0)
    if options.now is not None:
        now = datetime.datetime.fromisoformat(options.now)
    else:
        now = datetime.datetime.now()
    if options.verbose:
        print(f'time: {now}')
    config = read_config(options.config)

    # set constant
    utils.NONE_DATE_STR = config['none_date_str']
    
    # parse incidents
    parser = IncidentParser(
        meta_data_fields=config['meta_data_fields'],
        affected=config['affected'],
        level=config['level'],
        affected_aliases=config['affected_aliases'],
        is_verbose=options.verbose
    )
    for dir_path in config['incident_dirs']:
        parser.parse(dir_path)
    incidents = parser.incidents

    current_incidents = utils.select_current_incidents(incidents,
                                                       date=now)
    planned_maintenance = utils.select_planned_maintenance(incidents,
                                                           date=now)

    create_overview_page(current_incidents=current_incidents,
                         planned_maintenance=planned_maintenance,
                         config=config,
                         generated_at=generated_at)

    for service in parser.services:
        current_service_incidents = current_incidents[current_incidents.affected == service]
        planned_service_maintenance = planned_maintenance[planned_maintenance.affected == service]
        create_service_page(service, current_service_incidents, planned_service_maintenance, config, generated_at)

    for service in config.get('embed_services') or []:
        current_service_incidents = current_incidents[current_incidents.affected == service]
        planned_service_maintenance = planned_maintenance[planned_maintenance.affected == service]
        create_embed_page(service,
                          utils.display_affected(utils.add_href(current_service_incidents, prefix='../'),
                                                 config['affected_display_names']),
                          utils.display_affected(utils.add_href(planned_service_maintenance, prefix='../'),
                                                 config['affected_display_names']),
                          config)

    copy_resources(config)

    return 0


if __name__ == '__main__':
    status = main()
    sys.exit(status)
