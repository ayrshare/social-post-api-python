# Social Media APIs for Posting, Scheduling, and Analytics

![Ayrshare](https://raw.githubusercontent.com/ayrshare/social-post-api-python/main/images/ayrshare-logo.png)

The Social Media API is a Python wrapper SDK for [Ayrshare's APIs](https://www.ayrshare.com). While most capabilities are supported, this Python wrapper is not as feature complete as the [REST API](https://www.ayrshare.com/docs/introduction).

## What is Ayrshare?

Ayrshare is a powerful set of APIs that enable you to send social media posts, get analytics, manage comments, DMs, and more to *X/Twitter*, *Instagram*, *Facebook*, *LinkedIn*, *YouTube*, *Google Business Profile*, *Pinterest*, *TikTok*, *Reddit*, and *Telegram* on behalf of your users or clients.

The Ayrshare Social API handles setup and maintenance for the social networks—one integration for many platforms. See the [full list of features](https://www.ayrshare.com/docs/apis/overview).

Get started with a [free plan](https://www.ayrshare.com/pricing), or if you have a platform or manage multiple users check out the [Business Plan](https://www.ayrshare.com/business-plan-for-multiple-users/).

For more information on setup, see our installation [video](https://youtu.be/G8M6DZdtcMc) or our [Quick Start Guide](https://www.ayrshare.com/docs/quickstart).

## Installation

`pip install social-post-api`

To verify your install (no API key required): `python smoke_test.py`

## Setup

**1.** Create a free [Ayrshare account](https://app.ayrshare.com).

   ![Create a free Ayrshare account](https://raw.githubusercontent.com/ayrshare/social-post-api-python/main/images/signup.png)

**2.** Enable your social media accounts such as X/Twitter, Facebook, LinkedIn, Reddit, Instagram, Google Business Profile, Telegram, TikTok, or YouTube in the Ayrshare dashboard.

**3.** Copy your API Key from the Ayrshare dashboard. Used for authentication.

**X/Twitter:** Posting to X needs your own X app's OAuth 2.0 Client ID and Client Secret. Use `social.set_twitter_oauth2(client_id, client_secret)`. See [X/Twitter Credentials](#xtwitter-credentials-bring-your-own-keys) below and the [X setup guide](https://docs.ayrshare.com/x-api-setup).

## Getting Started

### Initialize Social Media API

Create a new Social Post object with your API Key.

``` python
from ayrshare import SocialPost
social = SocialPost('DJED-DKEP-SJWK-WJKS') # get an API Key at ayrshare.com
```

### X/Twitter Credentials (Bring Your Own Keys)

X/Twitter calls through Ayrshare need your own X app's credentials. Set them once on the `SocialPost` instance and every later request sends them, not only `post`.

Use your X app's OAuth 2.0 **Client ID** and **Client Secret**. X apps created on or after December 1, 2026 can post only with this pair. X shows the Client Secret once, when you set up user authentication, and the Client ID is on your app's **Keys & Tokens** page. See the [X setup guide](https://docs.ayrshare.com/x-api-setup).

``` python
import os
from ayrshare import SocialPost

social = SocialPost(os.environ['AYRSHARE_API_KEY'])
social.set_twitter_oauth2(os.environ['X_CLIENT_ID'], os.environ['X_CLIENT_SECRET'])

social.post({'post': 'Hello from my own X app', 'platforms': ['twitter']})
```

`set_twitter_oauth2(client_id, client_secret)` sends the `X-Twitter-OAuth2-Client-Id` and `X-Twitter-OAuth2-Client-Secret` headers. It raises `ValueError` if either value is `None`, empty or not a string, or has a space, line break or non-ASCII character. So it never sends half a pair or an empty header. `clear_twitter_oauth2()` stops sending them. Both return the instance, so you can chain them.

Keep the Client Secret in an environment variable or a secret manager, and never commit it.

Most accounts use one X app for all their users. If you use several X apps from one instance, clear both pairs before you set the next app's keys. Then the instance never sends the previous app's keys, even if `set_twitter_oauth2` raises or that app used the API Key pair:

``` python
social.clear_twitter_byo().clear_twitter_oauth2().set_twitter_oauth2(app_a_client_id, app_a_client_secret)
social.post({'post': 'Hello from app A', 'platforms': ['twitter']})

social.clear_twitter_byo().clear_twitter_oauth2().set_twitter_oauth2(app_b_client_id, app_b_client_secret)
social.post({'post': 'Hello from app B', 'platforms': ['twitter']})
```

#### Moving from the API Key and API Secret (OAuth 1.0a, deprecated)

If you change nothing, your code keeps working until **March 31, 2027**, when X turns OAuth 1.0a off for every app. After that, each X account still on OAuth 1.0a must link X again.

`set_twitter_byo(api_key, api_secret)` and `clear_twitter_byo()` still work. They send the `X-Twitter-OAuth1-Api-Key` and `X-Twitter-OAuth1-Api-Secret` headers. `set_twitter_byo` is deprecated and emits a `DeprecationWarning`. Python can hide this warning. To always see it, run Python with `-W default::DeprecationWarning`.

To move, replace the API Key pair with the Client ID and Client Secret of the **same X app**:

``` python
social.clear_twitter_byo().set_twitter_oauth2(os.environ['X_CLIENT_ID'], os.environ['X_CLIENT_SECRET'])
```

On the first X request that carries only the OAuth 2.0 pair, Ayrshare moves that X account to OAuth 2.0. Soon after, it moves your other X accounts linked with the same X app in the background, so one request can move them all. Most accounts don't need to link X again. If an account can't move, the request returns `419` and the `message` says why.

- **Check your keys with one request.** If Ayrshare can't move the account, nothing moves and the request fails. If it returns `419` or `556`, switch back with `social.clear_twitter_oauth2().set_twitter_byo(api_key, api_secret)` to keep posting. Check your Client ID and Client Secret, then wait about 15 minutes before you try again. If the `message` says X operations require your own API credentials, send one X request with the API Key pair, then try the Client ID pair again.
- **Use the same X app.** A Client ID from a different X app returns `419` and doesn't move the account. That account must link X again with the new app.
- **Don't rotate the Client Secret after you move.** Every account that moved stops working with a new secret and must link X again. If you need a new Client Secret, create it before you switch.

#### Sending both pairs

If you set both pairs, the SDK sends all four headers and Ayrshare picks the pair:

| X account | Pair Ayrshare uses |
| --- | --- |
| Linked with OAuth 2.0 | The Client ID and Client Secret. They must match the app the account was linked with. The API Key pair is not checked. |
| Linked with OAuth 1.0a | The API Key and API Secret. That request **does not move** the account to OAuth 2.0. The account still moves when another of your accounts on the same X app moves. |
| New link with `createLinkSession` or `generateJWT` | The Client ID and Client Secret. |

To move your accounts, send only the OAuth 2.0 pair.

#### Linking X accounts

`createLinkSession` and `generateJWT` send the same headers, so on an instance with `set_twitter_oauth2`, the linking URL uses your X app with no extra fields. You can instead pass the pair in the body as `twitterClientId` and `twitterClientSecret`, for example to create links for different X apps from one instance:

``` python
import os

social.createLinkSession({
    'profileKey': 'JI9s-kJII-9283-OMKM',
    'twitterClientId': os.environ['X_CLIENT_ID'],
    'twitterClientSecret': os.environ['X_CLIENT_SECRET'],
})
```

When the body has a complete pair, the SDK leaves off the instance's header pair of the same kind on that request, so the API doesn't refuse a duplicate pair (error `434`). This includes the deprecated `twitterApiKey` and `twitterApiSecret` body fields. A header pair of the other kind is still sent. The API prefers a Client ID pair, so an API Key pair in the body next to an instance with `set_twitter_oauth2` still links through OAuth 2.0. Later requests still send the headers.

After the user links X, every X request still needs the headers.

#### Errors

- `code: 419`: Ayrshare couldn't use the X credentials on the request. For example, none or only half a pair were sent, they don't match the X app the account was linked with, or X refused to move the account to OAuth 2.0. The `message` says which.
- `code: 556`: X is briefly unavailable. Try again later.
- `code: 272`: Ayrshare couldn't verify the X account with your keys, for example after the Client Secret was rotated. The `message` says what to do. Often the account must link X again.
- `code: 188` from `createLinkSession` or `generateJWT`: the Client ID pair for the link is incomplete or not valid, for example only `twitterClientId` was sent. The `message` says which.

### History, Post, Delete Example

This example posts to Twitter, Facebook, and LinkedIn. You need a free [Ayrshare](https://www.ayrshare.com) API key and those networks enabled in the dashboard. **X/Twitter needs your own X app's credentials**, as described in [X/Twitter Credentials](#xtwitter-credentials-bring-your-own-keys) above.

``` python
from ayrshare import SocialPost
social = SocialPost('8jKj782Aw8910dCN') # get an API Key at ayrshare.com

# Required for X/Twitter in `platforms`
social.set_twitter_oauth2('YOUR_X_CLIENT_ID', 'YOUR_X_CLIENT_SECRET')

postResult = social.post({'post': 'Nice Posting 2', 'platforms': ['twitter', 'facebook', 'linkedin']})
print(postResult)

# /post returns the Ayrshare post id at the top level as `id`. Per-platform
# IDs live under `postIds[]`, but delete/getPost/analytics all expect the
# Ayrshare-level id. See https://www.ayrshare.com/docs/apis/overview#social-post-id
deleteResult = social.delete({'id': postResult['id']})
print(deleteResult)

print(social.history())
```

## Social API

### Post

[Published a new post](https://www.ayrshare.com/docs/apis/post/overview) to the specified social networks either immediately or at scheduled future date with the Social API. Returns a promise that resolves to an object containing the post ID and post status (success, error). See the [post endpoint](https://www.ayrshare.com/docs/apis/post/post) for the full capabilities.

``` python
postResponse = social.post({
    # Required
    'post': 'Best post ever!',

  # Required: Social media platforms to post.
  # Accepts an array of strings with values: "facebook", "twitter", "linkedin", "pinterest", "reddit", or "telegram".
    'platforms': ['twitter', 'facebook', 'linkedin', 'pinterest', 'telegram', 'instagram'],

  # Optional: URLs of images to include in the post or for Instagram
  'mediaUrls': ['https://img.ayrshare.com/012/gb.jpg'],

  # Optional: Datetime to schedule a future post. 
  # Accepts an ISO-8601 UTC date time in format "YYYY-MM-DDThh:mm:ssZ". Example: 2021-07-08T12:30:00Z
  'scheduleDate': '2020-08-07T15:17:00Z',

  # Optional: Shorten links in the post for all platforms similar to bit.ly.
  # Only URLS starting with http or https will be shortened. Default value: true.
  'shorten_links': true
})
```

If `"twitter"` is included in `platforms`, call `social.set_twitter_oauth2(x_client_id, x_client_secret)` before `post` and any other X calls you make with the same instance. See [X/Twitter Credentials](#xtwitter-credentials-bring-your-own-keys).

### Delete

Delete a post with a given post ID, obtained from the "post" response. Returns a promise with the delete status. Also, can bulk delete multiple IDs at once using the "bulk" key. See the [delete endpoint](https://www.ayrshare.com/docs/apis/post/delete-post) for more details.

``` python
deleteResponse = social.delete({
    # Required
    'id': 'POST ID',                          # Optional, but required if "bulk" not present
    'bulk': ['Post ID 1', 'Post ID 2', ...]   # Optional, but required if "id" not present
  })
```

### Get Post

Get a post with a given post ID. Returns a promise that resolves to a post object. See the [get post endpoint](https://www.ayrshare.com/docs/apis/post/get-post) for more details.

``` python
getResponse = social.getPost({
    # Required
    'id': 'POST ID',
  })
```

### Retry Post

Retry a failed post with a given post ID. Returns a promise that resolves to an object with the post status. See the [retry post endpoint](https://www.ayrshare.com/docs/apis/post/retry-post) for more details.

``` python
retryResponse = social.retryPost({
    # Required
    'id': 'POST ID',
  })
```

### Update Post

Update a post with a given post ID. Returns a promise that resolves to an object with status and update info. See the [update post endpoint](https://www.ayrshare.com/docs/apis/post/update-post) for more details.

``` python
updateResponse = social.updatePost({
    'id': 'POST ID',                         # Required: ID of the post to update
    'scheduleDate': '2024-08-07T15:17:00Z',  # Optional: Datetime to schedule a future post.
    'approved': 'true',                         # Optional: Approve the post to send it.
    'youTubeOptions': {                         # Optional: YouTube specific options
      'title': 'New Title',
      'description': 'New Description',
      'visibility': 'unlisted',
      'categoryId': 24,
    },
    'notes': 'New notes',                      # optional: Notes about the post
  })
``` 

### History

Get a [history](https://www.ayrshare.com/docs/apis/history/overview) of all posts and their current status in descending order. Returns a promise that resolves to an array of post objects. See the [history endpoint](https://www.ayrshare.com/docs/apis/history/get-history) for more details.

``` python
historyResponse = social.history({
  'lastRecords': 10,    # optional: returns the last X number of history records
  'lastDays': 30,       # optional: returns the last X number of days of history records. Defaults to 30 if not present.
})
```

### Upload Media

Upload and store a new image. Returns a URL referencing the image. Can be used in "image_url" in "post". See the [media endpoint](https://www.ayrshare.com/docs/apis/media/overview) for more details.

``` python
uploadResponse = social.upload({
  # Required: The image as a Base64 encoded string. Example encoding: https://www.base64-image.de/
  'file': 'data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQ...',

  # Optional
  'fileName': 'test.png',

  # Optional
    'description': 'best image'
})
```

### Get Media

Get all media URLS. Returns a promise that resolves to an array of URL objects. See the [media endpoint](https://www.ayrshare.com/docs/apis/media/get-media-in-gallery) for more details.

``` python
mediaResponse = social.media()
```

### Verify Media Exists

Verify that the media file exists when uploaded. See the [media verify exists endpoint](https://www.ayrshare.com/docs/apis/media/verify-media-url) for more details.

``` python
verifyResponse = social.verifyMediaExists({
  # Required: URL of the media file
  'mediaUrl': 'https://img.ayrshare.com/012/gb.jpg',
})
```

### Resize Image

Get image resized according to social network requirements. See the [resize image endpoint](https://www.ayrshare.com/docs/apis/media/resize) for more details.

``` python
resizeResponse = social.resizeImage({
  'imageUrl': "https://theImage.jpg", # required: URL of the image to resize
  'platform': "facebook" # required: Platform to resize the image for. 
  'watermarkUrl': "https:#theWatermark.png", # optional: URL of the watermark image to add to the image.
  'effects': { color: "#A020F0" } # optional: Change opacity, colors, etc. See endpoint for more details.
  'dimensions': { width: 1200, height: 628 } # optional: Width and height of the image. Required if platform is not specified.
  'mode': "blur" # optional. See endpoint for more details.
})
```

### User

Get data about the logged in [user](https://www.ayrshare.com/docs/apis/user/overview), such as post quota, used quota, active social networks, and created date. See the [user endpoint](https://www.ayrshare.com/docs/apis/user/profile-details) for more details.

``` python
user = social.user()
```

### Shorten URL

Shorten a URL and return the shortened URL. See the [shorten endpoint](https://www.ayrshare.com/docs/apis/links/create-short-link) for more details.

``` python
shortenResponse = social.shorten({
    # Required: URL to shorten
    'url': 'https://theURLtoShorten.com/whatmore',
  })
```

### Analytics

Get [analytics](https://www.ayrshare.com/docs/apis/analytics/overview) on shortened links and shares, likes, shares, and impressions with for a post or at the accounts level. See the [analytics endpoint](https://www.ayrshare.com/docs/apis/analytics/post) for more details.

``` python
analytics = social.analyticsLinks({
  # Optional range 1-7, default 1 day.
  'lastDays': 3
})
```

``` python
analytics = social.analyticsPost({
  'id': 'Post ID',
  'platforms': ['twitter', 'linkedin'] # optional: filter by platform
})
```

### Social Analytics

Get analytics on a social network. Returns a promise that resolves to an object containing the analytics data. See the [social analytics endpoint](https://www.ayrshare.com/docs/apis/analytics/social) for more details.

```python
analytics = social.analyticsSocial({
  'platforms': ['twitter', 'linkedin'] # required
})
```

### Add an RSS or Substack Feed

Add a new RSS or Substack feed to auto post all new articles. Returns a promise that resolved to an object containing the feed ID. See [How to Automate Your Blog or Newsletter](https://www.ayrshare.com/how-to-automatically-post-your-blog-or-newsletter-to-social-media/) for more info.

``` python
feedResponse = social.addFeed({
  # Required: RSS or Substack feed URL
  'url': 'https://theRSSFeed',

  # Optional: Value: "rss" or "substack". 
  # If not set, defaults to "rss"
    'type': 'RSS',
})
```

### Delete an RSS or Substack Feed

Delete an RSS feed for a given ID.

``` python
feedResponse = social.deleteFeed({
  # Required: ID of the feed
  'id': 'Feed ID',
})
```

### Get Feeds

Get all registered RSS feeds. Returns a promise that resolves to an array of feed objects. See the [RSS Feeds](https://www.ayrshare.com/docs/apis/feeds/overview) for more details.

``` python
feedsResponse = social.getFeeds()
```

### Update Feed

Update an RSS feed for a given ID. Returns a promise that resolves to an object containing the feed ID. See the [update feed endpoint](https://www.ayrshare.com/docs/apis/feeds/update-feed) for more details.

``` python
feedResponse = social.updateFeed({
    'id': 'Feed ID', # required: ID of the feed
    'useFirstImage': 'true', # optional: Use the first image in the article to add to the post.
    'autoHashtag': 'true', # optional: Automatically add hashtags to the post.
  })
```

### Get Comments

Get comments for a post. See the [comments endpoint](https://www.ayrshare.com/docs/apis/comments/overview) for more details.

``` python
getCommentsResponse = social.getComments({
  # Required: ID of the Post
  'id': 'Post Id',
})
```

### Post a Comment

Add a comment to a post. See the [create comment endpoint](https://www.ayrshare.com/docs/apis/comments/post-comment) for more details.

``` python
postCommentResponse = social.postComment({
  # Required: ID of the Post
  'id': 'Post Id',
  'platforms': ['facebook', 'instagram'],
  'comment': 'The best comment ever!',
})
```

### Delete Comments

Delete either a single comment or all comments under a post that were sent via Ayrshare. Available for Facebook, Instagram, LinkedIn, Reddit, TikTok, X/Twitter, and YouTube. See the [delete comments endpoint](https://www.ayrshare.com/docs/apis/comments/post-comment) for more details.

``` python
deleteCommentResponse = social.deleteComments({
    'id': "Pkdo9sjk2", # required: Post top-level ID or social comment ID
    'platforms': ["instagram", "facebook"], # optional: Required only if using the social comment id.
  })
```

### Reply Comment

Reply to a comment. Available for Facebook, Instagram, LinkedIn, TikTok, X/Twitter, and YouTube. See the [reply comment endpoint](https://www.ayrshare.com/docs/apis/comments/reply-to-comment) for more details.

``` python
replyCommentResponse = social.replyComment({
    'commentId': 'Pkdo9sjk2', # required: The Ayrshare commentId returned from the POST comment endpoint. Be sure to use the top level commentId.
    'platforms': ['instagram', 'facebook'], # required: Array of platforms to post the reply. Values: facebook, instagram, linkedin, tiktok, twitter, youtube
    'comment': 'What a comment' # required: The reply to add to the comment.
  })
```

## Business Functions for Multiple Users - Business or Enterprise Plan Required

The [Business Plan](https://www.ayrshare.com/business-plan-for-multiple-users/) allows you to create, manage, and post on behalf of client profiles via the API or Dashboard GUI. You can [integrate](https://www.ayrshare.com/docs/multiple-users/business-plan-overview) Ayrshare into your platform, product, or agency and give your clients social media capabilities. Please [contact us](mailto:contact@ayrshare.com) with any questions.

A User Profile PROFILE_KEY can be set with the `setProfileKey` method.

``` python
social = SocialPost(API_KEY)
social.setProfileKey('PROFILE_KEY')
```

Replace `PROFILE_KEY` with the PROFILE_KEY of the profile you want to use.

Please see the [Authorization](https://www.ayrshare.com/docs/apis/overview#authorization) docs for more details.

### Create Profile

Create a new account [profile](https://www.ayrshare.com/docs/apis/profiles/overview) under the primary account. See the [create profile endpoint](https://www.ayrshare.com/docs/apis/profiles/create-profile) for more details.

``` python
createProfileResponse = social.createProfile({
    # Required: title
    'title': 'New Profile Title',
})
```

### Delete Profile

Delete a profile owned by the primary account. See the [delete profile endpoint](https://www.ayrshare.com/docs/apis/profiles/delete-profile) for more details.

``` python
deleteProfileResponse = social.deleteProfile({
    # Required: profileKey - the API Key of the profile to delete
    'profileKey': 'JI9s-kJII-9283-OMKM',
  })
```

### Create a Link Session

Create a URL your user opens to link their social accounts to a User Profile. This is the recommended way to create a linking URL: it needs no private key, and you can check or revoke the link before it expires. See the [create link session endpoint](https://www.ayrshare.com/docs/apis/profiles/create-link-session) for more details. For X, see [Linking X accounts](#linking-x-accounts).

``` python
profile_key = 'JI9s-kJII-9283-OMKM'

session = social.createLinkSession({
    'profileKey': profile_key, # Optional: the User Profile. Defaults to the key set with setProfileKey.
    'expiresIn': 60, # Optional: minutes until the link expires. Requires the Max Pack.
})
url = session['url'] # Send this to your user. Treat it like a password.
session_id = session['sessionId'] # Keep this to check or revoke the link.
```

A `profileKey` is sent as the `Profile-Key` header for that call only, never in the body. Pass it as `profileKey`: other spellings raise `ValueError`. So does an argument that isn't a dict, for all three link-session methods. The method raises `ValueError` before any request if there is no Profile-Key, or if it has a space, line break or non-ASCII character.

### Get a Link Session

Check whether the link is `pending`, `active`, `expired` or `revoked`, and which networks your user connected with it. See the [get link session endpoint](https://www.ayrshare.com/docs/apis/profiles/get-link-session) for more details.

``` python
state = social.getLinkSession({'sessionId': session_id})
```

### Revoke a Link Session

Stop a link from working before it expires. Revoking twice succeeds, so a retry is safe. Accounts already connected stay connected. See the [revoke link session endpoint](https://www.ayrshare.com/docs/apis/profiles/revoke-link-session) for more details.

``` python
social.revokeLinkSession({'sessionId': session_id})
```

Getting and revoking need no Profile-Key: the API finds the session by its ID and your API key, and returns `404` for a session that isn't yours. If you pass a `profileKey` or called `setProfileKey`, it is still sent, and the API refuses one that isn't valid (error `144`). They raise `ValueError` if `sessionId` isn't the 64-character ID from `createLinkSession`.

### Generate a JWT URL

The older way to create a linking URL. The API has deprecated it, with no removal date, and it keeps working. Use `createLinkSession` for new code. See the [generate JWT endpoint](https://www.ayrshare.com/docs/apis/profiles/generate-jwt) for more details. For X, see [Linking X accounts](#linking-x-accounts).

``` python
generateJWTResponse = social.generateJWT({
    'profileKey': 'JI9s-kJII-9283-OMKM',
  })
```

`privateKey` is no longer needed: the API accepts and ignores it, so existing code keeps working. `domain` is optional.

The link is for the `profileKey` in the body. On that request, the SDK leaves off the Profile-Key set with `setProfileKey`, because the API would use it instead.

### Update Profile

Update a profile owned by the primary account. See the [update profile endpoint](https://www.ayrshare.com/docs/apis/profiles/update-profile) for more details.

``` python
updateProfileResponse = social.updateProfile({
  'profileKey': 'JI9s-kJII-9283-OMKM',  #Required: profileKey - the API Key of the profile to update
  'title': 'This is a great new title' #Optional: the new title of the profile
  'disableSocial': ['facebook', 'linkedin'] #Optional: an array of social networks to disable
  'hideTitle': 'true' #Optional: hide the title of the profile
  'displayTitle': 'true' #Optional: display the title of the profile
  })
```

### Get Profiles

Get all the profiles associated with the primary account. See the [get profile endpoint](https://www.ayrshare.com/docs/apis/profiles/get-profiles) for more details.

``` python
getProfileResponse = social.getProfiles()
```

### Unlink Social Network

Unlink a social account for a given user profile owned by the primary account. See the [unlink social network endpoint](https://www.ayrshare.com/docs/apis/profiles/unlink-social-network) for more details.

``` python
unlinkResponse = social.unlinkSocial({
    'profileKey': "JI9s-kJII-9283-OMKM",     # Required: profileKey - the API Key of the profile to unlink for.
    'platform': "facebook"
  })
```

### Get Brand Info on a User

Get brand information on users and companies public social media accounts. See the [brand endpoint](https://www.ayrshare.com/docs/apis/brand/overview) for more details.

``` python
brandResponse = social.getBrandByUser({
    'platforms': ['instagram', 'facebook'],
    'instagramUser': '@ayrshare',
    'facebookUser': 'ayrshare',
  })
```

### Auto Hashtags

Automatically add hashtags to your post. See the [auto hashtags endpoint](https://www.ayrshare.com/docs/apis/hashtags/overview) for more details.

``` python
autoHashtagsResponse = social.autoHashtags({
    'post': 'I love social media', # required: Post text to add hashtags for.
    'position': 'auto' # optional: Position of the hashtags. Values: 'auto', 'end'. Default: 'auto'.
    'max': 2 # optional: Maximum number of hashtags to add, ranging 1-5. Default: 2.
})
```

### Recommend Hashtags

Get suggestions for hashtags based on a keyword. See the [recommend hashtags endpoint](https://www.ayrshare.com/docs/apis/hashtags/recommend-hashtags) for more details.

``` python
recommendHashtagsResponse = social.recommendHashtags({
    'keyword': 'social media', # required: Keyword to get hashtags for.
})
```

### Check Banned Hashtags

Check if a hashtag is banned on Instagram or other social networks. See the [check banned hashtags endpoint](https://www.ayrshare.com/docs/apis/hashtags/check-hashtags) for more details.

``` python
checkBannedHashtagsResponse = social.checkBannedHashtags({
    'hashtag': 'socialmedia', # required: Hashtag to check.
})
```

### Get All Reviews

Retrieve all the reviews for the specified platform. See the [get all reviews endpoint](https://www.ayrshare.com/docs/apis/reviews/get-reviews) for more details.

``` python
allReviewsResponse = social.reviews({
    'platform': 'facebook', # required: Platform to get reviews for. Currently available: "facebook", "gmb"
})
```

### Get Single Review

Retrieve a single review. See the [get single review endpoint](https://www.ayrshare.com/docs/apis/reviews/get-one-review) for more details.

``` python
singleReviewResponse = social.review({
    'id': 'Review ID', # required
    'platform': 'gmb', # required: Platform to get review for. Currently available: "gmb"
})
```

### Reply to Review

Reply to a review. See the [reply to review endpoint](https://www.ayrshare.com/docs/apis/reviews/reply-review) for more details.

``` python
replyReviewResponse = social.replyReview({
    'reviewId': 'Review ID', # required: Review ID to reply to.
    'platform': 'facebook', # required: Platform to reply to review for. Currently available: "facebook", "gmb"
    'reply': 'Thank you for the review' # required: Text of the reply to the review.
})
```

### Delete Review Reply

Delete a review reply. See the [delete review reply endpoint](https://www.ayrshare.com/docs/apis/reviews/reply-review) for more details.

``` python
deleteReplyReviewResponse = social.deleteReplyReview({
    'reviewId': 'Review ID', # required: Review ID to delete reply for.
    'platform': 'gmb', # required: Platform to delete reply for. Currently available: "gmb"
})
```

## Max Pack Required

### Generate Post

Generate a new social post using ChatGPT. Token limits applicable. See the [generate post endpoint](https://www.ayrshare.com/docs/apis/generate/post-text) for more details.

``` python
generatePostResponse = social.generatePost({
    'text': 'I love social media', # required: Description of what the post should be about. 
    'hashtags': 'true', #optional: Include hashtags in the post. Default: true
    'emojis': 'true', # optional: Include emojis in the post. Default: false
    'twitter': 'true', # optional: Construct a post 280 or few characters. Default: false
})
```

### Generate Rewrite

Generate variations of a social media post using ChatGPT. Token limits applicable. See the [generate rewrite endpoint](https://www.ayrshare.com/docs/apis/generate/rewrite-post) for more details.

``` python
generateRewriteResponse = social.generateRewrite({
    'post': 'I love social media', # required: The post text to be rewritten. 
    'emojis': 'true', # optional: Include emojis in the post. Default: false
    'hashtags': 'true', # optional: Include hashtags in the post. Default: false
    'twitter': 'true', # optional: Construct a post 280 or few characters. Default: false
    'rewrites': 5, # optional: Number of rewrites to generate. Default: 5
})
```

### Generate Transcription

Provide a transcription of a video file. See the [generate transcription endpoint](https://www.ayrshare.com/docs/apis/generate/transcribe-video) for more details.

``` python
generateTranscriptionResponse = social.generateTranscription({
  'videoUrl': 'https://theVideo.mp4', # required: URL encoded video URL. The video must be hosted by Ayrshare.
})
```

### Generate Translation

Translate text for a post to over 100 different languages. See the [generate translation endpoint](https://www.ayrshare.com/docs/apis/generate/translate-post) for more details.

``` python
generateTranslationResponse = social.generateTranslation({
  'text': 'I love social media', # required: The text to be translated.
  'lang': 'es', # required: The language code to translate the text to. 
})
```

### Generate Sentiment Analysis

Generate a sentiment analysis on a social media post or comment to understand if the text is positive, negative, or neutral and recommendations on improving the text for a more positive reaction. See the [generate sentiment analysis endpoint](https://www.ayrshare.com/docs/apis/generate/sentiment) for more details.

``` python
generateSentiment= social.generateSentiment({
  'text': 'I love social media' # required: The text to generate a sentiment analysis for.
})
```

### Generate Alt Text

Create AI-generated alt text for your images. See the [Generate Alt Text](https://www.ayrshare.com/docs/apis/generate/overview#generate-alt-text) section in the Generate API overview.

``` python
generateAltTextResponse = social.generateAltText({
    'url': 'https://theImage.jpg', # required: URL of the image to generate alt text for.
    'keywords': ['social media', 'ayrshare'], # optional: Keywords to help the AI generate better alt text.
    'lang': 'en' # optional: The language code to generate the alt text in. Default: 'en'
})
```

### Shorten link

Provide a URL and a shortened link will be returned. See the [shorten link endpoint](https://www.ayrshare.com/docs/apis/links/overview) for more details.

``` python
shortenLinkResponse = social.shortLink({
    'url': 'https://theURL.com', # required: URL to shorten.
    'utmId': '1234', # optional: UTM ID to track the link. See more details about utm parameters at endpoint link above.
    'utmSource': 'source', # optional
    'utmMedium': 'medium', # optional
    'utmCampaign': 'campaign', # optional
    'utmTerm': 'term', # optional
    'utmContent': 'content', # optional
})
```

### Analytics for Shortened Links

Return analytics for all shortened links or a single link for a given link ID. See the [analytics link endpoint](https://www.ayrshare.com/docs/apis/links/link-analytics) for more details.

``` python
analyticsLinkResponse = social.shortLinkAnalytics({
    'id': 'Link ID', # optional: Link ID to get analytics for.
    'fromCreatedDate': '2023-07-08T12:30:00Z', # optional: Get history of links shortened after this date.
    'toCreatedDate': '2023-07-08T12:30:00Z', # optional: Get history of links shortened before this date.
    'fromClickDate': '2023-07-08T12:30:00Z', # optional: Get history of links clicked after this date.
    'toClickDate': '2023-07-08T12:30:00Z', # optional: Get history of links clicked before this date.
})
```

### Additional Calls

- [Webhooks endpoints](https://www.ayrshare.com/docs/apis/webhooks/overview)
- unregisterWebhook
- listWebhook
- setAutoSchedule
- deleteAutoSchedule
- listAutoSchedule

## Other Packages & Integrations

We have other package and integrations such as [Node NPM](https://www.ayrshare.com/docs/packages-guides/nodejs), [Bubble.io](https://www.ayrshare.com/docs/packages-guides/bubble), [Make](https://www.ayrshare.com/docs/packages-guides/make), and [Airtable](https://www.ayrshare.com/docs/packages-guides/airtable).

### Information and Support

Additional examples, responses, etc. can be found at:

[RESTful API Endpoint Docs](https://www.ayrshare.com/docs/apis/overview)

[GitHub](https://github.com/ayrshare/social-post-api-python)

See our [changelog](https://www.ayrshare.com/docs/whatsnew/latest) for the latest and greatest.

Please [contact us](mailto:support@ayrshare.com) with your questions, or just to give us shout-out 📢!
