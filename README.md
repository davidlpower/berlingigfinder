# berlingigfinder
Based on your taste, Find gigs in Berlin for artists you know you already like and allow us suggest gigs for artists you might love.

# Setup
Requires Docker.

- Copy `db/example_password.txt` to `db/password.txt`
- Copy `backend/example_favourite_artists.json` to `backend/favourite_artists.json` and add your own favourite artists
- Start everything with `docker compose up -d --build`
- Open http://localhost:8000 for the recommendations (the first load can take a minute or two)
  - http://localhost serves the React frontend
  - http://localhost:8080/artists returns the recommendations as JSON
- After changing backend code, rebuild it with `docker compose up -d --build backend`
- Stop everything with `docker compose down`

## Import favourites from Apple Music (optional, macOS)
Reads play counts from the Music app's library, so no Apple Developer account is needed.
- Run `scripts/apple_music_top_artists.js | pbcopy` for your top 50 of all time
  - Change the count with a first number, e.g. `scripts/apple_music_top_artists.js 100 | pbcopy`
  - Limit to recent listening with a second number of days, e.g. `scripts/apple_music_top_artists.js 50 30 | pbcopy`. Music only keeps lifetime play counts and the last played date, so this keeps artists you've played in that window, ranked by lifetime plays
- Allow your terminal to control Music if macOS asks
- On the page, open "Edit favourite artists", replace the contents with the copied JSON, review, then Save
- Counts songs in your library and in any playlist, including plays from your iPhone when Sync Library is on. Songs streamed without adding them to your library or a playlist aren't included

## Import favourites from Spotify (optional)
Requires the Spotify app owner to have an active Premium subscription.

- Create an app at https://developer.spotify.com/dashboard, selecting the Web API
- Add the redirect URI `http://127.0.0.1:8000/spotify/callback` (Spotify does not accept `localhost`)
- Copy `example_spotify.env` to `spotify.env` and fill in the app's client ID and secret
- Restart the backend with `docker compose up -d backend`
- On the page, open "Edit favourite artists" and click "Import top artists from Spotify". Your top 50 artists fill the editor; review them, then Save
- While the app is in development mode, Spotify only lets allowlisted accounts sign in: add anyone other than yourself under User Management in the dashboard

Gig listings come from the Google Sheet embedded on https://mytrueintent.blogspot.com.

# Example Output

The following is an example of the sort of recommendations made by berling gig finder:
![alt text](images/example.png "Example Output")