import json
import time
import requests
import os
import subprocess
from datetime import datetime
from pydbus import SessionBus
from gi.repository import GLib

# Configuration (can be overridden by environment variables)
POINT_DIFF = int(os.environ.get("CLUTCH_POINT_DIFF", 5))
MINS_REMAINING = int(os.environ.get("CLUTCH_MINS_REMAINING", 5))
POLL_INTERVAL = int(os.environ.get("CLUTCH_POLL_INTERVAL", 60))
STATE_FILE = os.path.expanduser(os.environ.get("CLUTCH_STATE_FILE", "~/.cache/clutch_notifier_state.json"))

ESPN_API_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
STREAMED_API_URL = "https://streamed.pk/api/matches/basketball"
WATCH_BASE_URL = "https://streamed.pk/watch/"

# Shared D-Bus objects for notifications
try:
    bus = SessionBus()
    notifications = bus.get('.Notifications', 'org.freedesktop.Notifications')
    notification_urls = {}

    def on_action_invoked(id, action_key):
        if id in notification_urls and action_key == 'default':
            url = notification_urls[id]
            print(f"Opening URL: {url}")
            subprocess.run(['xdg-open', url])

    notifications.ActionInvoked.connect(on_action_invoked)
except Exception as e:
    print(f"Warning: Could not initialize D-Bus notifications: {e}")
    notifications = None

def get_streamed_matches():
    try:
        resp = requests.get(STREAMED_API_URL, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"Error fetching Streamed.pk matches: {e}")
        return []

def find_stream_url(streamed_matches, team1_short, team2_short):
    """
    Very crude mapping based on team names in the title.
    ESPN usually provides full names, or abbreviations.
    Streamed.pk titles look like "Phoenix Suns vs Philadelphia 76ers".
    """
    # Normalize team names for matching
    t1 = team1_short.lower()
    t2 = team2_short.lower()
    
    for match in streamed_matches:
        title = match.get("title", "").lower()
        if t1 in title and t2 in title:
            return f"{WATCH_BASE_URL}{match['id']}"
    return None

def send_notification(game_title, score_text, url):
    """
    Sends a notification using D-Bus and opens the URL when clicked.
    """
    print(f"Sending notification for: {game_title} ({score_text})")
    try:
        if notifications:
            # Notify(app_name, replaces_id, app_icon, summary, body, actions, hints, expire_timeout)
            nid = notifications.Notify(
                'NBA Clutch Notifier', 0, 'basketball', 
                game_title, score_text, 
                ['default', 'Open'], {}, 0
            )
            notification_urls[nid] = url
        else:
            raise Exception("D-Bus notifications not available")
    except Exception as e:
        print(f"Failed to send notification via D-Bus: {e}")
        # Fallback to notify-send without actions
        subprocess.run(["notify-send", game_title, f"{score_text}\n{url}"])

def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, 'r') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, 'w') as f:
        json.dump(state, f)

def check_for_clutch():
    print(f"Checking for clutch games at {datetime.now()}...")
    state = load_state()
    
    try:
        resp = requests.get(ESPN_API_URL, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"Error fetching ESPN data: {e}")
        return

    streamed_matches = get_streamed_matches()
    
    events = data.get("events", [])
    for event in events:
        status_type = event.get("status", {}).get("type", {})
        # state: 'in' means in progress
        if status_type.get("state") != "in":
            continue
            
        clock_seconds = event.get("status", {}).get("clock", 0)
        period = event.get("status", {}).get("period", 1)
        
        # We want 4th quarter or later
        if period < 4:
            continue
            
        # Within last minutes
        if clock_seconds > (MINS_REMAINING * 60):
            continue
            
        # Check scores
        competitions = event.get("competitions", [])
        if not competitions:
            continue
            
        competitors = competitions[0].get("competitors", [])
        if len(competitors) < 2:
            continue
            
        try:
            score1 = int(competitors[0].get("score", 0))
            score2 = int(competitors[1].get("score", 0))
            diff = abs(score1 - score2)
            
            team1_name = competitors[0].get("team", {}).get("shortDisplayName", "")
            team2_name = competitors[1].get("team", {}).get("shortDisplayName", "")
            
            if diff <= POINT_DIFF:
                game_id = event.get("id")
                
                # Check if we already notified for this game
                # In a real scenario, we might want to notify once per clutch window
                # or only if the window re-opens. Request says "should not send twice for same game".
                if state.get(game_id):
                    continue
                
                game_title = f"{team2_name} @ {team1_name}" # Away @ Home
                score_text = f"{score2} - {score1} ({event['status']['displayClock']} {period}Q)"
                
                url = find_stream_url(streamed_matches, competitors[0]['team']['location'], competitors[1]['team']['location'])
                if not url:
                    # Fallback to general schedule if specific link not found
                    url = "https://streamed.pk/schedule"
                
                send_notification(game_title, score_text, url)
                state[game_id] = True
                
        except (ValueError, TypeError) as e:
            print(f"Error parsing scores: {e}")
            continue

    save_state(state)

def main():
    while True:
        check_for_clutch()
        # Iterate GLib main context to process any incoming D-Bus signals
        ctx = GLib.MainContext.default()
        start_time = time.time()
        while time.time() - start_time < POLL_INTERVAL:
            if ctx.pending():
                ctx.iteration(False)
            time.sleep(0.1)

if __name__ == "__main__":
    main()
