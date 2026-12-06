#!/usr/bin/osascript -l JavaScript
// Prints your most played artists from the macOS Music app as favourite_artists JSON.
// Usage: scripts/apple_music_top_artists.js [limit] [days] | pbcopy   (default limit 50, all time)
// days keeps only tracks last played within that many days. Music only stores lifetime play
// counts and the last played date, so this filters to artists you still play rather than
// counting plays within the period.

function run(argv) {
    const limit = parseInt(argv[0] || '50', 10);
    const since = argv[1] ? new Date(Date.now() - parseInt(argv[1], 10) * 86400000) : null;

    // Compilations aren't always flagged, but their album artist is "Various" or "Various Artists"
    const isVarious = name => /^various( artists)?$/i.test(name.trim());

    const totals = {}, seen = new Set();
    // Every playlist, not just the library: playlist songs aren't always added to the library
    Application('Music').playlists().forEach(playlist => {
        const tracks = playlist.tracks;
        let ids;
        try { ids = tracks.persistentID(); } catch (e) { return; }
        if (!ids.length) return;
        const artists = tracks.artist(), albumArtists = tracks.albumArtist();
        const compilations = tracks.compilation(), plays = tracks.playedCount(), playedDates = tracks.playedDate();

        ids.forEach((id, i) => {
            if (seen.has(id)) return;
            seen.add(id);
            if (plays[i] === 0 || (since && !(playedDates[i] >= since))) return;
            // For compilations use the track's own artist rather than "Various Artists"
            const useTrackArtist = compilations[i] || isVarious(albumArtists[i]) || !albumArtists[i];
            const name = (useTrackArtist ? artists[i] : albumArtists[i]).trim();
            if (name && !isVarious(name)) totals[name] = (totals[name] || 0) + plays[i];
        });
    });

    const top = Object.keys(totals).sort((a, b) => totals[b] - totals[a]).slice(0, limit);
    return JSON.stringify({ artists: top }, null, 4);
}
