# ![Alt text](icon.png?raw=true "Google Calendar") Google Calendar

Safe Eyes plugin to show your next Google Calendar event on break screens.

**Version**: 0.0.1

**Developer**: Created for Safe Eyes

## Installation

### 1. Install Dependencies

```sh
sudo pip3 install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client
```

### 2. Set Up Google Calendar API Credentials

You need to create OAuth 2.0 credentials for your Google Calendar:

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project
3. Enable the Google Calendar API
4. Create a Service Account with Calendar API access
5. Download the service account credentials as a JSON file
6. Store the credentials file at: `~/.config/safeeyes/google-calendar-credentials.json`

Or use a different path and configure it in the plugin settings.

### 3. Install This Plugin

Install this plugin as explained in the [Installation Guide](https://github.com/safeeyes/safeeyes-plugins#installation)

### 4. Configure the Plugin

1. Start Safe Eyes and go to Settings → Plugins
2. Click on the gear button next to Google Calendar plugin
3. Configure:
   - **Path to OAuth Credentials File**: Path to your downloaded credentials JSON file (default: `~/.config/safeeyes/google-calendar-credentials.json`)
   - **Calendar ID**: The calendar to fetch events from (default: `primary` for your main calendar)
   - **Time Zone**: Your time zone for event display (default: `UTC`)

### 5. Test the Plugin

Take a break to see your next calendar event displayed on the break screen.

## Features

- Shows your next upcoming Google Calendar event
- Displays event title, start/end times, and location (if available)
- Supports multiple calendars
- Respects your time zone for time display

## Troubleshooting

- **"Calendar service not initialized"**: Check that your credentials file exists and has the correct path
- **"No upcoming events"**: You don't have any events scheduled in the selected calendar
- **"Authentication error"**: Your credentials may have expired or be invalid
- **API quota exceeded**: You've hit Google's API rate limits; wait a while before trying again

## License

GPL v3
