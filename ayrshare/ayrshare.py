import re
import warnings
from urllib.parse import urlencode

import requests

base = 'https://api.ayrshare.com/api/'

ERROR_MSG = {
    "status":
    "error",
    "message":
    "Wrong parameters. Please verify at https://docs.ayrshare.com/rest-api/endpoints",
}

# X/Twitter credential headers. See https://docs.ayrshare.com/x-api-setup
_X_OAUTH2_CLIENT_ID = 'X-Twitter-OAuth2-Client-Id'
_X_OAUTH2_CLIENT_SECRET = 'X-Twitter-OAuth2-Client-Secret'
_X_OAUTH1_API_KEY = 'X-Twitter-OAuth1-Api-Key'
_X_OAUTH1_API_SECRET = 'X-Twitter-OAuth1-Api-Secret'

# The OAuth 2.0 pair's headers, lower-cased.
_X_OAUTH2_HEADERS = frozenset(name.lower() for name in (
    _X_OAUTH2_CLIENT_ID,
    _X_OAUTH2_CLIENT_SECRET,
))

# The OAuth 1.0a headers, lower-cased: the API Key pair and the optional
# access token pair, which this SDK has no setter for.
_X_OAUTH1_HEADERS = frozenset(name.lower() for name in (
    _X_OAUTH1_API_KEY,
    _X_OAUTH1_API_SECRET,
    'X-Twitter-OAuth1-Access-Token',
    'X-Twitter-OAuth1-Access-Token-Secret',
))

_X_OAUTH1_DEPRECATION = (
    "set_twitter_byo() is deprecated: X turns OAuth 1.0a off for every app on "
    "March 31, 2027. Use set_twitter_oauth2(client_id, client_secret) with "
    "the same X app's OAuth 2.0 Client ID and Client Secret instead. "
    "See https://docs.ayrshare.com/x-api-setup"
)


def _legacy_header_value(value):
    """The value set_twitter_byo sends, or None to send nothing.

    Text (str or bytes) is stripped, and empty text becomes None; the API read
    an empty header as absent anyway. Any other value, None included, is
    returned unchanged, as in 1.3.0.
    """
    if isinstance(value, (str, bytes)):
        value = value.strip()
        return value or None
    return value


def _require_credential(method, name, value):
    """Return value stripped, or raise ValueError. Never puts the value in the message."""
    if not isinstance(value, str):
        raise ValueError(
            f'{method}: {name} must be a non-empty string, got {type(value).__name__}'
        )
    value = value.strip()
    if not value:
        raise ValueError(f'{method}: {name} must be a non-empty string, got an empty string')
    # X keys are printable ASCII with no spaces. Anything else can't go in a
    # header, and requests would later raise with the value in its message.
    if not all(33 <= ord(char) <= 126 for char in value):
        raise ValueError(
            f'{method}: {name} must not contain spaces, line breaks or non-ASCII characters'
        )
    return value


def _remove_headers(headers, names):
    """Remove these header names from a dict, whatever their case."""
    lowered = {name.lower() for name in names}
    for key in [key for key in headers if key.lower() in lowered]:
        del headers[key]


def _has_pair(mapping, first, second):
    """Whether both values are present and truthy, as the API checks."""
    return bool(mapping.get(first) and mapping.get(second))


def _link_headers(headers, data):
    """The headers generateJWT and createLinkSession send for this body.

    A complete X key pair in the body is used for the link, so the header pair
    of the same kind is left off: the same kind of pair in both places makes
    the API refuse the request (error 434). A complete header pair of the
    other kind stays on. The API prefers a Client ID pair, so a body API Key
    pair next to a header Client ID pair still links through OAuth 2.0, which
    keeps working after X turns OAuth 1.0a off. Half a header pair of the
    other kind is left off, since the API would refuse it.
    """
    if not isinstance(data, dict):
        return headers
    body_oauth2 = _has_pair(data, 'twitterClientId', 'twitterClientSecret')
    body_oauth1 = _has_pair(data, 'twitterApiKey', 'twitterApiSecret')
    if not (body_oauth2 or body_oauth1):
        return headers
    lowered = {name.lower(): value for name, value in headers.items()}
    header_oauth2 = _has_pair(lowered, _X_OAUTH2_CLIENT_ID.lower(), _X_OAUTH2_CLIENT_SECRET.lower())
    header_oauth1 = _has_pair(lowered, _X_OAUTH1_API_KEY.lower(), _X_OAUTH1_API_SECRET.lower())
    drop = set()
    if body_oauth2 or not header_oauth2:
        drop |= _X_OAUTH2_HEADERS
    if body_oauth1 or not header_oauth1:
        drop |= _X_OAUTH1_HEADERS
    return {name: value for name, value in headers.items() if name.lower() not in drop}


# The body fields the API reads a User Profile key from. The API prefers a
# Profile-Key header over all of them.
_BODY_PROFILE_KEY_FIELDS = ('profileKey', 'profileKeys', 'profilekey', 'profilekeys')


def _jwt_headers(headers, data):
    """The headers for one generateJWT call.

    The X headers follow _link_headers. When the body names a User Profile,
    the Profile-Key header is left off, because the API would use the header
    and link a different profile than the one in the body.
    """
    headers = _link_headers(headers, data)
    if isinstance(data, dict) and any(data.get(field) for field in _BODY_PROFILE_KEY_FIELDS):
        headers = dict(headers)
        _remove_headers(headers, ('Profile-Key',))
    return headers


# A link session ID is the 64-character lower-case hexadecimal ID the API
# returns. Checking it keeps any other value out of the request path.
_LINK_SESSION_ID = re.compile(r'[0-9a-f]{64}')


def _link_session_options(method, options):
    """The argument of a link-session method: a dict, or None for an empty one."""
    if options is None:
        return {}
    if not isinstance(options, dict):
        raise ValueError(f'{method}: the argument must be a dict, got {type(options).__name__}')
    return options


def _link_session_headers(method, headers, options, required=True):
    """The headers for a link-session call, with its Profile-Key.

    A profileKey in options is sent as the Profile-Key header for this call
    only. Once given it must be a usable key, so it never falls back to the
    instance's key and links the wrong profile. The key, from options or from
    the instance, is checked like the X keys, so a malformed one never reaches
    requests, whose error would include it.

    With required=False and no key at all, the call goes without one. The API
    finds a session by its ID and your API key, so getting and revoking need
    no Profile-Key.
    """
    for field in _BODY_PROFILE_KEY_FIELDS[1:]:
        if field in options:
            raise ValueError(f'{method}: pass the User Profile key as profileKey, not {field}')
    headers = dict(headers)
    if 'profileKey' in options:
        name, value = 'profileKey', options['profileKey']
    else:
        found = [value for key, value in headers.items() if key.lower() == 'profile-key']
        value = found[-1] if found else None
        if value is None or (isinstance(value, str) and not value.strip()):
            if not required:
                _remove_headers(headers, ('Profile-Key',))
                return headers
            raise ValueError(
                f'{method}: a Profile-Key is required. Pass profileKey or call setProfileKey first'
            )
        name = 'Profile-Key'
    profile_key = _require_credential(method, name, value)
    _remove_headers(headers, ('Profile-Key',))
    headers['Profile-Key'] = profile_key
    return headers


def _link_session_id(method, options):
    session_id = options.get('sessionId')
    if not isinstance(session_id, str) or not _LINK_SESSION_ID.fullmatch(session_id):
        raise ValueError(
            f'{method}: sessionId must be the 64-character ID returned by createLinkSession'
        )
    return session_id


def doPost(type, data, headerData):
    if data is None:
        data = {}

    data["source"] = "pypi"
    payload = data
    headers = headerData
    r = requests.post(base + type, json=payload, headers=headers)
    return r.json()

def doPut(type, data, headerData):
    if data is None:
        data = {}

    data["source"] = "pypi"
    payload = data
    headers = headerData
    r = requests.put(base + type, json=payload, headers=headers)
    return r.json()

# Build the parameters for the request and handle arrays
def buildParams (data) :
    params = {}
    for key, value in data.items():
        if type(value) is list:
            for i in range(len(value)):
                params[key + "[" + str(i) + "]"] = value[i]
        else:
            params[key] = value
    return params

def doGet(type, params, headerData):
    if params is None:
        params = {}

    params["source"] = "pypi"
    headers = headerData
    r = requests.get("{}{}?{}".format(base, type, urlencode(buildParams(params))),
                     headers=headers)
    return r.json()


def doDelete(type, data, headerData):
    if data is None:
        data = {}

    data["source"] = "pypi"
    payload = data
    headers = headerData
    r = requests.delete(base + type, json=payload, headers=headers)
    return r.json()


class SocialPost:
    def __init__(self, API_KEY):
        self.API_KEY = API_KEY
        self.headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + API_KEY
        }

    def setProfileKey(self, PROFILE_KEY):
        """Set or update the Profile-Key in the headers"""
        if PROFILE_KEY:
            self.headers['Profile-Key'] = PROFILE_KEY
        return self

    def set_twitter_oauth2(self, client_id, client_secret):
        """Send your X app's OAuth 2.0 Client ID and Client Secret on every later request.

        Sets the X-Twitter-OAuth2-Client-Id and X-Twitter-OAuth2-Client-Secret
        headers. X apps created on or after December 1, 2026 can post only
        with this pair.

        Raises ValueError if either value is missing, empty or not a string
        (for example None from a missing environment variable), or contains a
        space, line break or non-ASCII character. A pair set earlier is kept
        when it raises. Surrounding whitespace is removed.

        Returns self, so calls can be chained.
        See https://docs.ayrshare.com/x-api-setup
        """
        client_id = _require_credential('set_twitter_oauth2', 'client_id', client_id)
        client_secret = _require_credential('set_twitter_oauth2', 'client_secret', client_secret)
        _remove_headers(self.headers, _X_OAUTH2_HEADERS)
        self.headers[_X_OAUTH2_CLIENT_ID] = client_id
        self.headers[_X_OAUTH2_CLIENT_SECRET] = client_secret
        return self

    def clear_twitter_oauth2(self):
        """Stop sending the X OAuth 2.0 headers. Does nothing if none are set."""
        _remove_headers(self.headers, _X_OAUTH2_HEADERS)
        return self

    def set_twitter_byo(self, api_key, api_secret):
        """Send your X app's OAuth 1.0a API Key and API Secret on every later request.

        Deprecated: X turns OAuth 1.0a off for every app on March 31, 2027,
        and X apps created on or after December 1, 2026 can't post with the
        API Key pair. Use set_twitter_oauth2(client_id, client_secret) instead.
        This method keeps working until then, and emits a DeprecationWarning.

        Sets the X-Twitter-OAuth1-Api-Key and X-Twitter-OAuth1-Api-Secret
        headers. None or an empty value is not sent.

        Returns self, so calls can be chained.
        """
        warnings.warn(_X_OAUTH1_DEPRECATION, DeprecationWarning, stacklevel=2)
        for name, value in ((_X_OAUTH1_API_KEY, api_key), (_X_OAUTH1_API_SECRET, api_secret)):
            value = _legacy_header_value(value)
            _remove_headers(self.headers, (name,))
            if value is not None:
                self.headers[name] = value
        return self

    def clear_twitter_byo(self):
        """Stop sending the X OAuth 1.0a headers. Does nothing if none are set."""
        _remove_headers(self.headers, (_X_OAUTH1_API_KEY, _X_OAUTH1_API_SECRET))
        return self

    def post(self, data, headers=None):
        return doPost("post", data, self.headers)

    def delete(self, data=None):
        return doDelete("delete", data, self.headers)
        
    def getPost(self, data=None):
        if data is None:
            data = {}

        id = ""

        if 'id' in data:
            id = '/' + data.get('id')

        return doGet("post" + id, data, self.headers)
    
    def retryPost(self, data=None):
        return doPut("post/retry", data, self.headers)
    
    def updatePost(self, data=None):
        return doPut("post", data, self.headers)

    def history(self, params=None):
        if params is None:
            params = {}

        id = ""

        if 'id' in params:
            id = '/' + params.get('id')

        return doGet("history" + id, params, self.headers)

    def media(self, params=None):
        return doGet("media", params, self.headers)
    
    def verifyMediaExists(self, params=None):
        return doPost("media/urlExists", params, self.headers)
    
    def mediaUploadUrl(self, params=None):
        return doGet("media/uploadUrl", params, self.headers)
    
    def mediaMeta(self, params=None):
        return doGet("media/meta", params, self.headers)
    
    def resizeImage(self, data=None):
        return doPost("media/resize", data, self.headers)

    def analyticsPost(self, data=None):
        return doPost("analytics/post", data, self.headers)
    
    def analyticsSocial(self, params=None):
        return doPost("analytics/social", params, self.headers)

    def user(self, params=None):
        return doGet("user", params, self.headers)

    def upload(self, data=None):
        return doPost("upload", data, self.headers)

    def addFeed(self, data=None):
        return doPost("feed", data, self.headers)

    def deleteFeed(self, data=None):
        return doDelete("feed", data, self.headers)
    
    def getFeeds(self, params=None):
        return doGet("feed", params, self.headers)
    
    def updateFeed(self, data=None):
        return doPut("feed", data, self.headers)

    def createProfile(self, data=None):
        return doPost("profiles/create-profile", data, self.headers)

    def deleteProfile(self, data=None):
        return doDelete("profiles/delete-profile", data, self.headers)
    
    def updateProfile(self, data=None):
        return doPut("profiles/profile", data, self.headers)
    
    def getProfiles(self, params=None):
        return doGet("profiles", params, self.headers)

    def generateJWT(self, data=None):
        """Create a linking URL. See https://www.ayrshare.com/docs/apis/profiles/generate-jwt

        X keys for the link can come from this instance's headers or from the
        body (twitterClientId and twitterClientSecret, or the deprecated
        twitterApiKey and twitterApiSecret). When the body has a complete pair,
        this call leaves off the instance's X headers that would compete with
        it. Later requests still send them. See "Linking X accounts" in the README.

        When the body has a profileKey, this call leaves off the instance's
        Profile-Key header, so the link is for the profile in the body.

        The API has deprecated this endpoint, with no removal date, and it keeps
        working. Use createLinkSession for new code.
        """
        headers = _jwt_headers(self.headers, data)
        return doPost("profiles/generateJWT", data, headers)

    def createLinkSession(self, data=None):
        """Create a linking URL for one User Profile. See https://www.ayrshare.com/docs/apis/profiles/create-link-session

        The API recommends this over generateJWT: it needs no private key, and
        you can check the link with getLinkSession and revoke it with
        revokeLinkSession. Returns the API response, with the sessionId and the
        url (or a token in connect mode without a network).

        data is the request body, for example expiresIn, allowedSocial or
        redirect. Two kinds of field are handled by the SDK:

        - profileKey: optional. Sent as the Profile-Key header for this call
          only, in place of the key set with setProfileKey. It is not sent in
          the body.
        - X keys (twitterClientId and twitterClientSecret, or the deprecated
          twitterApiKey and twitterApiSecret): as with generateJWT, a complete
          pair in the body leaves off the instance's X headers that would
          compete with it on this call.

        Raises ValueError if data is not a dict, if there is no Profile-Key,
        or if the key (from profileKey or setProfileKey) is not a
        non-empty string without spaces, line breaks or non-ASCII characters.
        Your data is not changed.
        """
        options = _link_session_options('createLinkSession', data)
        headers = _link_session_headers('createLinkSession', self.headers, options)
        body = {key: value for key, value in options.items() if key != 'profileKey'}
        return doPost("profiles/link-sessions", body, _link_headers(headers, body))

    def getLinkSession(self, params=None):
        """Get the state of a link session: pending, active, expired or revoked. See https://www.ayrshare.com/docs/apis/profiles/get-link-session

        params: {'sessionId': ...} from createLinkSession. No Profile-Key is
        needed: the API finds the session by its ID and your API key. A
        'profileKey' given here, or the key set with setProfileKey, is still
        sent, and the API refuses one that isn't valid.

        Raises ValueError if params is not a dict, if sessionId is not a
        64-character ID, or if the Profile-Key is malformed as for
        createLinkSession.
        """
        options = _link_session_options('getLinkSession', params)
        session_id = _link_session_id('getLinkSession', options)
        headers = _link_session_headers('getLinkSession', self.headers, options, required=False)
        return doGet("profiles/link-sessions/" + session_id, None, headers)

    def revokeLinkSession(self, data=None):
        """Revoke a link session, so its linking URL stops working. See https://www.ayrshare.com/docs/apis/profiles/revoke-link-session

        Revoking twice succeeds, so a retry is safe. data: {'sessionId': ...}
        from createLinkSession. No Profile-Key is needed, as for
        getLinkSession.

        Raises ValueError if data is not a dict, if sessionId is not a
        64-character ID, or if the Profile-Key is malformed as for
        createLinkSession.
        """
        options = _link_session_options('revokeLinkSession', data)
        session_id = _link_session_id('revokeLinkSession', options)
        headers = _link_session_headers('revokeLinkSession', self.headers, options, required=False)
        return doDelete("profiles/link-sessions/" + session_id, None, headers)
    
    def unlinkSocial(self, data=None):
        return doDelete("profiles/social", data, self.headers)

    def postComment(self, data=None):
        return doPost("comments", data, self.headers)

    def getComments(self, params=None):
        if params is None:
            params = {}

        id = ""

        if 'id' in params:
            id = '/' + params.get('id')

        return doGet("comments" + id, params, self.headers)
    
    def deleteComments(self, data=None):
        if data is None:
            data = {}

        id = ""

        if 'id' in data:
            id = '/' + data.get('id')

        return doDelete("comments" + id, data, self.headers)
    
    def replyComment(self, data=None):
        return doPost("comments/reply", data, self.headers)

    def setAutoSchedule(self, data=None):
        return doPost("auto-schedule/set", data, self.headers)

    def deleteAutoSchedule(self, data=None):
       return doDelete("auto-schedule/delete", data, self.headers)


    def listAutoSchedule(self, params=None):
        return doGet("auto-schedule/list", params, self.headers)


    def registerWebhook(self, data=None):
        return doPost("hook/webhook", data, self.headers)

    def unregisterWebhook(self, data=None):
        return doDelete("hook/webhook", data, self.headers)

    def listWebhooks(self, params=None):
        return doGet("hook/webhook", params, self.headers)
    
    def getBrandByUser(self, params=None):
        return doGet("brand/byUser", params, self.headers)
    
    def generatePost(self, params=None):
        return doPost("generate/post", params, self.headers)
    
    def generateRewrite(self, params=None):
        return doPost("generate/rewrite", params, self.headers)
    
    def generateTranscription(self, params=None):
        return doPost("generate/transcription", params, self.headers)
    
    def generateTranslation(self, params=None):
        return doPost("generate/translate", params, self.headers)
    
    def generateAltText(self, params=None):
        return doPost("generate/altText", params, self.headers)
    
    def generateSentiment(self, params=None):
        return doPost("generate/sentiment", params, self.headers)
    
    def autoHashtags(self, params=None):
        return doPost("hashtags/auto", params, self.headers)
    
    def recommendHashtags(self, params=None):
        return doGet("hashtags/recommend", params, self.headers)
    
    def checkBannedHashtags(self, params=None):
        return doGet("hashtags/banned", params, self.headers)
    
    def shortLink(self, params=None):
        return doPost("links", params, self.headers)
    
    def shortLinkAnalytics(self, params=None):
        if params is None:
            params = {}

        id = ""

        if 'id' in params:
            id = '/' + params.get('id')

        return doGet("links" + id, params, self.headers)
    
    def reviews(self, params=None):
        return doGet("reviews", params, self.headers)
    
    def review(self, params=None):
        if params is None:
            params = {}

        id = ""

        if 'id' in params:
            id = '/' + params.get('id')

        return doGet("reviews" + id, params, self.headers)
    
    def reviewReply(self, params=None):
        return doPost("reviews", params, self.headers)
    
    def deleteReviewReply(self, params=None):
        return doDelete("reviews", params, self.headers)

