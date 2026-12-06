import json
import os
import secrets
from html import escape
from urllib.parse import quote, urlencode
import requests as req
from flask import Flask
from flask import jsonify
from flask import request
from flask import redirect
from db_manager import DBManager, FAVOURITES_FILE
from related_artists import RelatedArtists
from gig_list_parser import GigListParser

server = Flask(__name__)

relatedArtists = RelatedArtists()
gigListParser = GigListParser()

# Web search URLs per service; Instagram has no public search page, so use a site search
SEARCH_URLS = {
    'Apple Music': 'https://music.apple.com/search?term={}',
    'Spotify': 'https://open.spotify.com/search/{}',
    'YouTube': 'https://www.youtube.com/results?search_query={}',
    'Instagram': 'https://www.google.com/search?q=site%3Ainstagram.com+{}',
}

BADGE_STYLE = """<style>
.badges { display: none; margin-left: 8px; }
li:hover .badges { display: inline; }
.badges a { font-size: 11px; padding: 1px 6px; margin-right: 4px; border-radius: 8px; background: #eee; color: #333; text-decoration: none; }
.badges a:hover { background: #ccc; }
</style>"""

# How many of the closest related artists to match gigs against (music-map lists about 50)
DEPTH_OPTIONS = [5, 10, 20, 30, 40, 50]
DEFAULT_DEPTH = 40

def getDepth():
    return request.args.get('depth', default=DEFAULT_DEPTH, type=int)

# An artist searched for this request only, not saved to favourites
def getExtraArtist():
    return request.args.get('extra', default='').strip()

def searchForm(depth, extra):
    options = "".join(
        f"<option value='{d}'{' selected' if d == depth else ''}>{d}</option>"
        for d in DEPTH_OPTIONS
    )
    return (
        "<form>"
        f"Related artist depth: <select name='depth' onchange='this.form.submit()'>{options}</select> "
        f"Temporary artist: <input name='extra' value='{escape(extra)}' placeholder='Search once, not saved'> "
        "<button>Search</button>"
        "</form>"
    )

def favouritesJson(artists):
    return json.dumps({"artists": artists}, indent=4, ensure_ascii=False)

def favouritesEditor(content=None, expanded=False):
    if content is None:
        with open(FAVOURITES_FILE) as json_file:
            content = json_file.read()
    return (
        f"<details{' open' if expanded else ''}><summary>Edit favourite artists</summary>"
        "<p><a href='/spotify/login'>Import top artists from Spotify</a></p>"
        "<p>Apple Music: on your Mac run <code>scripts/apple_music_top_artists.js | pbcopy</code> and paste the result here.</p>"
        "<form method='post' action='/favourites'>"
        f"<textarea name='json' rows='20' cols='60'>{escape(content)}</textarea><br>"
        "<button>Save</button>"
        "</form></details>"
    )

def searchBadges(artist):
    links = "".join(
        f"<a href='{url.format(quote(artist, safe=''))}' target='_blank' rel='noopener'>{name}</a>"
        for name, url in SEARCH_URLS.items()
    )
    return f"<span class='badges'>{links}</span>"

# Set up database
conn = None
if not conn:
    conn = DBManager(password_file='/run/secrets/db-password')
    conn.populate_db()

# get all gigs in Berlin
giglist = None
if not giglist:
    giglist = gigListParser.get_gig_list()

def createNewGigList(depth, extra=''):
    global conn
    fav_artists = conn.get_all_favourite_artists()
    if extra:
        fav_artists.append(extra)

    response = {}
    if giglist:
        for artist in fav_artists:
            # find all related artists
            related_artists = relatedArtists.get_related_artists(artist)[0:depth]

            if not related_artists:
                # not found on music-map
                response[artist] = None
            else:
                response[artist] = []
                for possible_match in related_artists:
                    for gig in giglist:
                        if possible_match in gig['artist']:
                            recommendation = {
                                "artist": gig['artist'],
                                "venue": gig['venue'],
                                "date": gig['date'],
                                "status": 'still on' if gig['status'] == '' else gig['status'],
                                "source": possible_match
                            }
                            response[artist].append(recommendation)
    return response

@server.route('/')
def displayGigs():
    depth = getDepth()
    extra = getExtraArtist()
    artists_and_gigs = createNewGigList(depth, extra)
    response = BADGE_STYLE + favouritesEditor() + searchForm(depth, extra)

    not_found = [artist for artist, gigs in artists_and_gigs.items() if gigs is None]
    if not_found:
        response += (
            f"<p><b>Not found on music-map:</b> {escape(', '.join(not_found))}<br>"
            "<i>Check the spelling, add collaborations as separate artists, and try \"and\" in place of \"&amp;\".</i></p>"
        )

    if artists_and_gigs:
        for artist, gigs in artists_and_gigs.items():
            if gigs is None:
                continue
            response += f"<h2>Because you like {artist}</h2>"
            response += "<ul>"
            if gigs:
                for gig in gigs:
                    status = 'still on' if gig['status'] == '' else gig['status']
                    response += f"<li><b>{gig['artist']}</b> is playing in <b>{gig['venue']}</b> on the <b>{gig['date']}</b> - Status: <b>{status}</b> <code title='Recommendation based off artist {gig['source']}'>&#9432;</code>{searchBadges(gig['artist'])}</li>"
                response += "</ul></br>"
            else:
                response += f'<li><i>There are no gigs in Berlin by artists similar to {artist}.</i></li></ul></br>'
    else:
        response += '<h1>No Gigs Found In Berlin!</h1>'

    return response


@server.route('/artists')
def artists():
    response = createNewGigList(getDepth(), getExtraArtist())
    return jsonify(response)


@server.route('/favourites', methods=['POST'])
def saveFavourites():
    try:
        artists = json.loads(request.form['json'])["artists"]
        if not all(isinstance(artist, str) for artist in artists):
            raise TypeError
    except (ValueError, KeyError, TypeError):
        return 'Invalid JSON: expected {"artists": ["Artist", ...]}. Go back to fix it.', 400

    with open(FAVOURITES_FILE, 'w') as json_file:
        json_file.write(favouritesJson(artists))
    conn.populate_db()
    return redirect('/')


# Spotify only accepts loopback IPs (not "localhost") for http redirect URIs
SPOTIFY_REDIRECT_URI = 'http://127.0.0.1:8000/spotify/callback'
spotify_states = set()

def spotifyCredentials():
    return os.environ.get('SPOTIFY_CLIENT_ID'), os.environ.get('SPOTIFY_CLIENT_SECRET')

def spotifyError(resp):
    return f"Spotify request failed ({resp.status_code}): {escape(resp.text)}", 502


@server.route('/spotify/login')
def spotifyLogin():
    client_id, client_secret = spotifyCredentials()
    if not (client_id and client_secret):
        return 'Spotify is not set up: add SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET to spotify.env (see README).', 500

    state = secrets.token_urlsafe(16)
    spotify_states.add(state)
    return redirect('https://accounts.spotify.com/authorize?' + urlencode({
        'client_id': client_id,
        'response_type': 'code',
        'redirect_uri': SPOTIFY_REDIRECT_URI,
        'scope': 'user-top-read',
        'state': state
    }))


@server.route('/spotify/callback')
def spotifyCallback():
    state = request.args.get('state')
    if state not in spotify_states:
        return 'Spotify sign-in failed: unknown state. Try again.', 400
    spotify_states.discard(state)
    if 'error' in request.args:
        return f"Spotify sign-in failed: {escape(request.args['error'])}", 400

    token_resp = req.post('https://accounts.spotify.com/api/token', auth=spotifyCredentials(), data={
        'grant_type': 'authorization_code',
        'code': request.args.get('code'),
        'redirect_uri': SPOTIFY_REDIRECT_URI
    })
    if not token_resp.ok:
        return spotifyError(token_resp)
    top_resp = req.get(
        'https://api.spotify.com/v1/me/top/artists',
        params={'limit': 50, 'time_range': 'medium_term'},
        headers={'Authorization': f"Bearer {token_resp.json()['access_token']}"}
    )
    if not top_resp.ok:
        return spotifyError(top_resp)

    artists = [artist['name'] for artist in top_resp.json()['items']]
    return (
        f"<p>Imported your {len(artists)} top artists from Spotify. Review them, then Save to replace your favourites.</p>"
        + favouritesEditor(favouritesJson(artists), expanded=True)
    )


if __name__ == '__main__':
    server.run()
