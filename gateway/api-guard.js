// Checks every myMPD API call before it is passed on. All calls share one address, so nginx alone
// can't tell them apart.

/**
 * What people without admin rights may do. Everything else is refused, including methods that a later
 * myMPD version adds. Scripts can run commands on the server, so changing them must stay out of this list.
 */
const FOR_EVERYONE = [
    /^PLAYER_(?!OUTPUT_ATTRIBUTES_SET$)/,
    /^QUEUE_/,
    /^JUKEBOX_/,
    /^PLAYLIST_(?!RM_ALL$)/,
    /^SMARTPLS_/,
    /^WEBRADIO(DB_(?!UPDATE$)|_FAVORITE_)/,
    /^DATABASE_(ALBUM_DETAIL|ALBUM_LIST|FILESYSTEM_LIST|LIST_RANDOM|SEARCH|TAG_LIST)$/,
    /^STICKER_(FIND|GET|GET_ALL|NAMES|PLAYCOUNT)$/,
    /^(HOME_ICON|PARTITION|PICTURE|LAST_PLAYED|SCRIPT)_LIST$/,
    /^(HOME_ICON|LYRICS|SETTINGS)_GET$/,
    /^(LIKE|PRESET_APPLY|RATING|SCRIPT_EXECUTE|SONG_COMMENTS|SONG_DETAILS|STATS)$/,
];
const PREFIX = 'MYMPD_API_';

function isAllowed(method, role) {
    if (typeof method !== 'string' || !method.startsWith(PREFIX)) return false;
    const name = method.slice(PREFIX.length);
    return role === 'admin' || FOR_EVERYONE.some((pattern) => pattern.test(name));
}

function refuse(r, status, message) {
    r.headersOut['Content-Type'] = 'application/json';
    r.headersOut['Cache-Control'] = 'no-store';
    const error = { facility: 'session', severity: 'error', message: message, data: {} };
    r.return(status, JSON.stringify({ jsonrpc: '2.0', id: 0, error: error }));
}

function check(r) {
    // Another site can't send this type without asking first, and the answer to that is no.
    if (r.method !== 'POST' || !/^application\/json\b/i.test(r.headersIn['Content-Type'] || '')) {
        refuse(r, 400, 'Invalid API request');
        return;
    }
    let call;
    try {
        call = JSON.parse(r.requestText);
    } catch (e) {
        call = null;
    }
    if (call === null || typeof call !== 'object' || Array.isArray(call)) {
        refuse(r, 400, 'Invalid API request');
        return;
    }
    // Naming options also saves them as a preset, which a timer may rely on.
    const savesPreset = call.method === `${PREFIX}PLAYER_OPTIONS_SET` && 'name' in Object(call.params);
    const role = r.variables.user_role;
    if (!isAllowed(call.method, role) || (savesPreset && role !== 'admin')) {
        refuse(r, 403, 'Only an administrator can do this.');
        return;
    }
    // Written out again, so myMPD can't read it differently, such as when a key is there twice.
    r.variables.api_body = JSON.stringify({
        jsonrpc: call.jsonrpc,
        id: call.id,
        method: call.method,
        params: call.params,
    });
    r.internalRedirect('@mympd_api');
}

export default { check };
