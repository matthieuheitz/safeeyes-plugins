#!/usr/bin/env python
# Safe Eyes is a utility to remind you to take break frequently
# to protect your eyes from eye strain.

# Copyright (C) 2017  Gobinath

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
calendar_id = None
time_zone = None
next_event = None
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
    global calendar_id
    global time_zone
    
    credentials_path = plugin_config.get('credentials_path', '')
    calendar_id = plugin_config.get('calendar_id', 'primary')
    time_zone = plugin_config.get('time_zone', 'UTC')
    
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
    except Exception as e:
        logging.error('Failed to initialize Google Calendar service: %s', e)
        service = None


def get_widget_title(break_obj):
    """
    Return the widget title.
    """
    global next_event
    next_event = _get_next_event()
    
    if next_event:
        return 'Next Event'
    return None


def get_widget_content(break_obj):
    """
    Return the next event details.
    """
    if next_event:
        return _format_event(next_event)
    return None


def _get_next_event() -> Optional[dict]:
    """
    Fetch the next event from Google Calendar.
    """
    global service
    global event_error
    
    if not service:
        event_error = 'Calendar service not initialized'
        return None
    
    try:
        # Get current time
        now = datetime.utcnow().isoformat() + 'Z'
        
        # Query for the next 1 event
        events_result = service.events().list(
            calendarId=calendar_id,
            timeMin=now,
            maxResults=1,
            singleEvents=True,
            orderBy='startTime',
            timeZone=time_zone
        ).execute()
        
        events = events_result.get('items', [])
        
        if events:
            event = events[0]
            event_error = None
            return event
        else:
            event_error = 'No upcoming events'
            return None
            
    except HttpError as error:
        event_error = f'Calendar API error: {error}'
        logging.error(event_error)
        return None
    except RefreshError as error:
        event_error = f'Authentication error: {error}'
        logging.error(event_error)
        return None
    except Exception as e:
        event_error = f'Error fetching calendar: {e}'
        logging.error(event_error)
        return None


def _format_event(event: dict) -> str:
    """
    Format event details for display.
    """
    try:
        title = event.get('summary', 'No Title')
        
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
            end_str = 'All Day'
        else:
            end_str = 'Unknown'
        
        # Get location if available
        location = event.get('location', '')
        
        # Format the output
        time_info = f'{start_str} - {end_str}'
        
        if location:
            return f'{title}\n{time_info}\n📍 {location}'
        else:
            return f'{title}\n{time_info}'
            
    except Exception as e:
        logging.error(f'Error formatting event: {e}')
        return 'Error displaying event'
