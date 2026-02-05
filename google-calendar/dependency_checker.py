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
Dependency checker for Google Calendar plugin
"""

import subprocess
import sys
import os


def check_dependencies():
    """
    Check if all required Python modules are installed.
    """
    dependencies = [
        'google.auth',
        'google.oauth2',
        'google.auth.transport',
        'googleapiclient'
    ]
    
    missing = []
    for module in dependencies:
        try:
            __import__(module)
        except ImportError as e:
            missing.append((module, str(e)))
    
    if missing:
        print('Missing dependencies:')
        for module, error in missing:
            print(f'  - {module}')
        
        print('\nPython paths being searched:')
        for path in sys.path:
            exists = os.path.exists(path)
            print(f'  {"✓" if exists else "✗"} {path}')
        
        print('\nTo install missing dependencies, run:')
        print('  pip3 install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client')
        return False
    
    return True


if __name__ == '__main__':
    if not check_dependencies():
        sys.exit(1)
    print('All dependencies are satisfied')
