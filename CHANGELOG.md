# Changelog

## [1.4.0] 2026-12-09

- Added `set_twitter_oauth2(client_id, client_secret)` and `clear_twitter_oauth2()`. They send your X app's OAuth 2.0 Client ID and Client Secret as the `X-Twitter-OAuth2-Client-Id` and `X-Twitter-OAuth2-Client-Secret` headers on every request. `set_twitter_oauth2` raises `ValueError` if a value is missing, empty, not a string, or contains a space, line break or non-ASCII character.
- Deprecated `set_twitter_byo(api_key, api_secret)`. It still sends the OAuth 1.0a headers and now emits a `DeprecationWarning`, which fails builds that treat warnings as errors. X turns OAuth 1.0a off for every app on March 31, 2027. After that date, X accounts still on OAuth 1.0a must link X again.
- To move, send the OAuth 2.0 pair of the same X app instead of the API Key pair. Accounts linked with the API Key pair move to OAuth 2.0 on their first X request that carries only the OAuth 2.0 pair. Your other accounts on the same X app move soon after, in the background. Most accounts don't need to link X again. See the README.
- `set_twitter_byo` no longer sends an empty or whitespace-only header, and removes surrounding whitespace. Before, an empty value went out as an empty header, which the API read as absent, and a value with leading whitespace made every request raise `InvalidHeader`.
- `clear_twitter_byo` removes its headers even if the header name uses different capital letters.
- `generateJWT` uses a complete X key pair passed in the body (`twitterClientId` and `twitterClientSecret`, or `twitterApiKey` and `twitterApiSecret`) for the link, and leaves off the instance's header pair of the same kind on that request. Before, a pair of the same kind in the headers made the API refuse the request with error `434`. A header pair of the other kind is still sent, and the API prefers a Client ID pair, so an API Key pair in the body still links through OAuth 2.0 when the instance has a Client ID pair.
- Added `createLinkSession(data)`, `getLinkSession(params)` and `revokeLinkSession(data)` for the link session endpoints, the recommended way to create a linking URL. A link session needs no private key, and you can check or revoke it before it expires. A `profileKey` passed to these methods is sent as the `Profile-Key` header for that call only. `createLinkSession` needs a Profile-Key; `getLinkSession` and `revokeLinkSession` don't. `createLinkSession` handles X keys in the body the same way as `generateJWT`. The API has deprecated `generateJWT`, with no removal date. It keeps working and the SDK doesn't warn about it.
- `generateJWT` with a `profileKey` in the body no longer sends the instance's `Profile-Key` header on that request. Before, on an instance with `setProfileKey`, the API used the header and linked the instance's profile, not the one in the body.
- README: X/Twitter section rewritten for OAuth 2.0, with how to move from the API Key pair and what happens when both pairs are sent. New sections for the link session methods. The logo and the sign-up screenshot work again; two screenshots that no longer loaded are removed.
- Packaging: the package no longer installs a top-level `tests` package next to `ayrshare`.

No method was removed and no arguments changed. The only new failure is the warning, in builds that treat warnings as errors.

## [1.3.0] 2026-05-08

- Added `set_twitter_byo(api_key, api_secret)` and `clear_twitter_byo()` for X/Twitter Bring-Your-Own-Keys support. When set, every outbound request includes `X-Twitter-OAuth1-Api-Key` and `X-Twitter-OAuth1-Api-Secret` headers — required for X/Twitter operations now that Ayrshare's BYO requirement is enforced (as of March 31, 2026).
- README: removed duplicated paragraphs, fixed typos (e.g. capabilities, Google Business Profile), corrected links (update post, generate alt text), tightened intro copy.

## [1.2.5] 2026-01-20
- Updates missing endpoint base url reference from app.ayrshare.com to api.ayrshare.com

## [1.2.4] 2024-12-13

- Updated `setProfileKey` method to set the profile key for the SocialPost object.

## [1.2.3] 2024-12-13

- Updated README with new docs.

## [1.2.1] 2024-09-20

- Added new endpoints with examples including resize, verify, generate, webhooks, and more. Please see README for details.
- Added new test cases.
- Switch endpoint calls from app.ayrshare.com to api.ayrshare.com.
- Updated packages.

## [1.1.1] 2022-11-17

- Updated code examples and docs.

No breaking changes.
