# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.

# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
"""
Show the next Google Calendar event on break screen.
"""

import logging
import os
from datetime import datetime, timedelta
from typing import Optional

from gi.repository import GLib

# Google API imports (optional at import time; handled at runtime)
try:
    from google.auth.transport.requests import Request
    from google.oauth2.service_account import Credentials as ServiceAccountCredentials
    from google.oauth2.credentials import Credentials as UserCredentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.exceptions import RefreshError
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
except Exception:
    # Missing dependencies will be handled when the plugin initializes
    Request = None
    ServiceAccountCredentials = None
    UserCredentials = None
    InstalledAppFlow = None
    RefreshError = None
    build = None
    HttpError = None

service = None
time_zone = None
only_selected_calendars = True
today_events = []
event_error = None

# OAuth scopes and token filename
SCOPES = ['https://www.googleapis.com/auth/calendar.readonly']
TOKEN_FILENAME = 'google-calendar-token.json'


def init(ctx, safeeyes_config, plugin_config):
    """
    Initialize the plugin.
    """
    logging.debug('Initialize Google Calendar plugin')
    global service
    global time_zone
    global only_selected_calendars
    
    credentials_path = plugin_config.get('credentials_path', '')
    only_selected_calendars = plugin_config.get('only_selected_calendars', True)
    
    # Expand ~ to home directory
    if credentials_path:
        credentials_path = os.path.expanduser(credentials_path)

    if not credentials_path or not os.path.exists(credentials_path):
        logging.warning('Google Calendar credentials file not found at %s', credentials_path)
        service = None
        return

    # If googleapiclient is not available, we cannot proceed
    if build is None:
        logging.error('googleapiclient or auth libraries are not installed')
        service = None
        return

    # Try service account JSON first (contains client_email and private_key)
    try:
        with open(credentials_path, 'r') as fh:
            raw = fh.read()
        if 'client_email' in raw and 'private_key' in raw:
            try:
                creds = ServiceAccountCredentials.from_service_account_file(
                    credentials_path, scopes=SCOPES
                )
                service = build('calendar', 'v3', credentials=creds)
                logging.info('Google Calendar service initialized (service account)')
                # Fetch timezone from primary calendar
                try:
                    primary_calendar = service.calendars().get(calendarId='primary').execute()
                    time_zone = primary_calendar.get('timeZone', 'UTC')
                    logging.info(f'Using timezone: {time_zone}')
                except Exception as e:
                    logging.warning(f'Could not fetch calendar timezone: {e}')
                    time_zone = 'UTC'
                return
            except Exception as e:
                logging.error('Failed to initialize service account credentials: %s', e)
                service = None
                return
    except Exception:
        pass

    # Otherwise, treat as OAuth client config and perform/restore InstalledAppFlow
    token_path = os.path.join(os.path.dirname(credentials_path), TOKEN_FILENAME)
    creds = None
    try:
        if os.path.exists(token_path):
            creds = UserCredentials.from_authorized_user_file(token_path, SCOPES)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                # Run local server flow once to obtain user consent/token
                if InstalledAppFlow is None:
                    logging.error('google-auth-oauthlib is not installed; cannot run OAuth flow')
                    service = None
                    return
                flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
                creds = flow.run_local_server(port=0)
            # Save the credentials for the next run
            try:
                with open(token_path, 'w') as tokenf:
                    tokenf.write(creds.to_json())
                os.chmod(token_path, 0o600)
            except Exception:
                logging.exception('Failed to save token file')

        service = build('calendar', 'v3', credentials=creds)
        logging.info('Google Calendar service initialized (user OAuth)')
        # Fetch timezone from primary calendar
        try:
            primary_calendar = service.calendars().get(calendarId='primary').execute()
            time_zone = primary_calendar.get('timeZone', 'UTC')
            logging.info(f'Using timezone: {time_zone}')
        except Exception as e:
            logging.warning(f'Could not fetch calendar timezone: {e}')
            time_zone = 'UTC'
    except Exception as e:
        logging.error('Failed to initialize Google Calendar service: %s', e)
        service = None


def get_widget_title(break_obj):
    """
    Return the widget title.
    """
    global today_events
    today_events = _get_today_events()
    
    if today_events:
        return f"Upcoming Today ({len(today_events)})"
    return None


def get_widget_content(break_obj):
    """
    Return all today's event details.
    """
    if today_events:
        return _format_events(today_events)
    return None


def _get_today_events() -> list:
    """
    Fetch remaining events from today (from now until end of day) across all calendars.
    """
    global service
    global event_error
    global only_selected_calendars
    global time_zone
    
    if not service:
        event_error = 'Calendar service not initialized'
        return []
    
    try:
        # Get list of all calendars
        calendar_list = service.calendarList().list().execute()
        calendars = calendar_list.get('items', [])
        
        if not calendars:
            event_error = 'No calendars found'
            return []
        
        # Get current time in the calendar's timezone using zoneinfo (Python 3.9+)
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(time_zone or 'UTC')
        
        # Get current time in the user's timezone
        now_local = datetime.now(tz)
        
        # End of today in the user's timezone
        today_end_local = now_local.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        # Convert to UTC for the API call (which expects UTC)
        time_min = now_local.astimezone(ZoneInfo('UTC')).isoformat()
        time_max = today_end_local.astimezone(ZoneInfo('UTC')).isoformat()
        
        all_events = []
        
        # Fetch events from each calendar
        for calendar in calendars:
            cal_id = calendar['id']
            
            # Check if we should filter by selected/visible calendars
            if only_selected_calendars:
                # The 'selected' field indicates if the calendar is checked in the sidebar
                if not calendar.get('selected', False):
                    logging.debug(f'Skipping unselected calendar: {calendar.get("summary", cal_id)}')
                    continue
            
            try:
                events_result = service.events().list(
                    calendarId=cal_id,
                    timeMin=time_min,
                    timeMax=time_max,
                    singleEvents=True,
                    orderBy='startTime',
                    timeZone=time_zone
                ).execute()
                
                events = events_result.get('items', [])
                
                # Add calendar info to each event for display
                for event in events:
                    event['_calendar_name'] = calendar.get('summary', 'Unknown Calendar')
                    event['_calendar_color'] = calendar.get('backgroundColor', '#000000')
                
                all_events.extend(events)
                
            except HttpError as error:
                logging.warning(f'Error fetching events from calendar {cal_id}: {error}')
                continue
        
        # Sort all events by start time
        all_events.sort(key=lambda e: e.get('start', {}).get('dateTime', e.get('start', {}).get('date', '')))
        
        event_error = None
        return all_events
            
    except HttpError as error:
        event_error = f'Calendar API error: {error}'
        logging.error(event_error)
        return []
    except RefreshError as error:
        event_error = f'Authentication error: {error}'
        logging.error(event_error)
        return []
    except Exception as e:
        event_error = f'Error fetching calendars: {e}'
        logging.error(event_error)
        return []


def _format_events(events: list) -> str:
    """
    Format multiple events for display.
    """
    try:
        formatted_lines = []
        
        for event in events:
            title = event.get('summary', 'No Title')
            calendar_name = event.get('_calendar_name', '')
            
            # Parse start time
            start = event.get('start', {})
            if 'dateTime' in start:
                start_time = datetime.fromisoformat(start['dateTime'].replace('Z', '+00:00'))
                start_str = start_time.strftime('%H:%M')
            elif 'date' in start:
                # All-day event
                start_str = 'All Day'
            else:
                start_str = 'Unknown'
            
            # Parse end time
            end = event.get('end', {})
            if 'dateTime' in end:
                end_time = datetime.fromisoformat(end['dateTime'].replace('Z', '+00:00'))
                end_str = end_time.strftime('%H:%M')
            elif 'date' in end:
                end_str = ''
            else:
                end_str = ''
            
            # Get location if available
            location = event.get('location', '')
            
            # Format the event
            if start_str == 'All Day':
                time_info = '🕐 All Day'
            else:
                time_info = f'🕐 {start_str} - {end_str}' if end_str else f'🕐 {start_str}'
            
            event_line = f'• {title} ({calendar_name})\n  {time_info}'
            
            if location:
                event_line += f'\n  📍 {location}'
            
            formatted_lines.append(event_line)
        
        # This GLib function is one that might be useful to put directly in
        # plugin_manager.py:get_break_screen_widgets(), around the 'content' variable.
        # This way, not every plugin has to do that individually.
        return GLib.markup_escape_text('\n\n'.join(formatted_lines))
            
    except Exception as e:
        logging.error(f'Error formatting events: {e}')
        return 'Error displaying events'
