from ayrshare import SocialPost

from tests.test_x_oauth2 import (
    API_KEY_HEADER,
    API_SECRET_HEADER,
    CLIENT_ID_HEADER,
    CLIENT_SECRET_HEADER,
    MockedHttpTestCase,
    set_oauth1_quietly,
    x_headers,
)

SESSION_ID = 'c7a2434e72e91bde27579efde0fd6dd0b74ceee29a471fd368407f273708c2e8'


def profile(profile_key='PROFILE_KEY'):
    return SocialPost('API_KEY').setProfileKey(profile_key)


class CreateLinkSessionTest(MockedHttpTestCase):
    def test_posts_the_body_with_the_instance_profile_key(self):
        result = profile().createLinkSession({'expiresIn': 60, 'allowedSocial': ['twitter']})
        headers, url, body = self.sent('post')
        self.assertTrue(url.endswith('/profiles/link-sessions'))
        self.assertEqual(headers['Profile-Key'], 'PROFILE_KEY')
        self.assertEqual(headers['Authorization'], 'Bearer API_KEY')
        self.assertEqual(body, {'expiresIn': 60, 'allowedSocial': ['twitter'], 'source': 'pypi'})
        self.assertEqual(result, {'status': 'success'})

    def test_no_body_is_allowed(self):
        profile().createLinkSession()
        _, _, body = self.sent('post')
        self.assertEqual(body, {'source': 'pypi'})

    def test_profile_key_moves_from_the_body_to_the_header_for_that_call_only(self):
        social = profile('INSTANCE_KEY')
        social.createLinkSession({'profileKey': ' CALL_KEY ', 'expiresIn': 5})
        headers, _, body = self.sent('post')
        self.assertEqual(headers['Profile-Key'], 'CALL_KEY')
        self.assertNotIn('profileKey', body)
        self.assertEqual(social.headers['Profile-Key'], 'INSTANCE_KEY')

    def test_profile_key_replaces_a_header_set_by_hand_in_any_case(self):
        social = SocialPost('API_KEY')
        social.headers['profile-key'] = 'INSTANCE_KEY'
        social.createLinkSession({'profileKey': 'CALL_KEY'})
        headers, _, _ = self.sent('post')
        self.assertEqual(
            {name: value for name, value in headers.items() if name.lower() == 'profile-key'},
            {'Profile-Key': 'CALL_KEY'},
        )

    def test_profile_key_works_without_set_profile_key(self):
        SocialPost('API_KEY').createLinkSession({'profileKey': 'CALL_KEY'})
        headers, _, _ = self.sent('post')
        self.assertEqual(headers['Profile-Key'], 'CALL_KEY')

    def test_does_not_change_the_callers_dict(self):
        data = {'profileKey': 'CALL_KEY', 'expiresIn': 5}
        profile().createLinkSession(data)
        self.assertEqual(data, {'profileKey': 'CALL_KEY', 'expiresIn': 5})

    def test_refuses_a_missing_profile_key_before_any_request(self):
        with self.assertRaisesRegex(ValueError, 'Profile-Key is required'):
            SocialPost('API_KEY').createLinkSession({'expiresIn': 5})
        self.requests.post.assert_not_called()

    def test_refuses_a_bad_profile_key_without_falling_back(self):
        for bad in (None, '', '   ', 7, b'KEY'):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, 'profileKey must be a non-empty string'):
                    profile('INSTANCE_KEY').createLinkSession({'profileKey': bad})
        self.requests.post.assert_not_called()

    def test_refuses_a_profile_key_that_is_not_a_header_value_without_echoing_it(self):
        for bad in ('SECRET\nKEY', 'SECRET\r\nX-Evil: 1', 'SECRET KEY', 'SECRET\tKEY', 'SECR\u00c9T'):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, 'profileKey must not contain') as caught:
                    profile().createLinkSession({'profileKey': bad})
                self.assertNotIn('SECR', str(caught.exception))
        self.requests.post.assert_not_called()

    def test_refuses_a_malformed_instance_profile_key_without_echoing_it(self):
        for bad in ('SECRET\nKEY', 'SECRET KEY', 'SECR\u00c9T', b'SECRET'):
            with self.subTest(bad=bad):
                social = SocialPost('API_KEY')
                social.headers['Profile-Key'] = bad
                with self.assertRaisesRegex(ValueError, 'Profile-Key must') as caught:
                    social.createLinkSession()
                self.assertNotIn('SECR', str(caught.exception))
        self.requests.post.assert_not_called()

    def test_strips_the_instance_profile_key_for_that_call_only(self):
        social = SocialPost('API_KEY')
        social.headers['profile-key'] = '  INSTANCE_KEY '
        social.createLinkSession()
        headers, _, _ = self.sent('post')
        self.assertEqual(
            {name: value for name, value in headers.items() if name.lower() == 'profile-key'},
            {'Profile-Key': 'INSTANCE_KEY'},
        )
        self.assertEqual(social.headers['profile-key'], '  INSTANCE_KEY ')

    def test_body_client_pair_keeps_api_key_headers_when_both_header_pairs_are_set(self):
        social = set_oauth1_quietly(profile().set_twitter_oauth2('cid', 'csec'), 'ak', 'as')
        social.createLinkSession({'twitterClientId': 'body-cid', 'twitterClientSecret': 'body-csec'})
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {API_KEY_HEADER: 'ak', API_SECRET_HEADER: 'as'})

    def test_body_api_key_pair_keeps_client_id_headers_when_both_header_pairs_are_set(self):
        social = set_oauth1_quietly(profile().set_twitter_oauth2('cid', 'csec'), 'ak', 'as')
        social.createLinkSession({'twitterApiKey': 'body-ak', 'twitterApiSecret': 'body-as'})
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {CLIENT_ID_HEADER: 'cid', CLIENT_SECRET_HEADER: 'csec'})

    def test_refuses_a_body_that_is_not_a_dict(self):
        for bad in ([], 'expiresIn=5', 5):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, 'must be a dict'):
                    profile().createLinkSession(bad)
        self.requests.post.assert_not_called()

    def test_sends_the_instance_x_headers_when_the_body_has_no_x_keys(self):
        profile().set_twitter_oauth2('cid', 'csec').createLinkSession({'expiresIn': 5})
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {CLIENT_ID_HEADER: 'cid', CLIENT_SECRET_HEADER: 'csec'})

    def test_body_client_pair_leaves_the_x_headers_off_that_call_only(self):
        social = profile().set_twitter_oauth2('cid', 'csec')
        social.createLinkSession({'twitterClientId': 'body-cid', 'twitterClientSecret': 'body-csec'})
        headers, _, body = self.sent('post')
        self.assertEqual(x_headers(headers), {})
        self.assertEqual(body['twitterClientId'], 'body-cid')
        self.assertEqual(social.headers[CLIENT_ID_HEADER], 'cid')

    def test_body_api_key_pair_keeps_the_instance_oauth2_headers(self):
        # The API prefers the header Client ID pair, so the new account links
        # through OAuth 2.0 and keeps working after X turns OAuth 1.0a off.
        social = profile().set_twitter_oauth2('cid', 'csec')
        social.createLinkSession({'twitterApiKey': 'body-ak', 'twitterApiSecret': 'body-as'})
        headers, _, body = self.sent('post')
        self.assertEqual(x_headers(headers), {CLIENT_ID_HEADER: 'cid', CLIENT_SECRET_HEADER: 'csec'})
        self.assertEqual(body['twitterApiKey'], 'body-ak')

    def test_body_api_key_pair_leaves_the_api_key_headers_off(self):
        social = set_oauth1_quietly(profile(), 'ak', 'as')
        social.createLinkSession({'twitterApiKey': 'body-ak', 'twitterApiSecret': 'body-as'})
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {})

    def test_body_client_pair_keeps_a_complete_api_key_header_pair(self):
        social = set_oauth1_quietly(profile(), 'ak', 'as')
        social.createLinkSession({'twitterClientId': 'body-cid', 'twitterClientSecret': 'body-csec'})
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {API_KEY_HEADER: 'ak', API_SECRET_HEADER: 'as'})

    def test_body_client_pair_drops_half_an_api_key_header_pair(self):
        social = set_oauth1_quietly(profile(), 'ak', '')
        social.createLinkSession({'twitterClientId': 'body-cid', 'twitterClientSecret': 'body-csec'})
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {})

    def test_refuses_other_spellings_of_profile_key(self):
        for field in ('profileKeys', 'profilekey', 'profilekeys'):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, 'as profileKey, not ' + field):
                    profile('INSTANCE_KEY').createLinkSession({field: 'OTHER_KEY'})
                with self.assertRaisesRegex(ValueError, 'as profileKey, not ' + field):
                    profile().getLinkSession({'sessionId': SESSION_ID, field: 'OTHER_KEY'})
                with self.assertRaisesRegex(ValueError, 'as profileKey, not ' + field):
                    profile().revokeLinkSession({'sessionId': SESSION_ID, field: 'OTHER_KEY'})
        self.requests.post.assert_not_called()
        self.requests.get.assert_not_called()
        self.requests.delete.assert_not_called()

    def test_half_body_pair_keeps_the_headers_for_the_api_to_refuse(self):
        social = profile().set_twitter_oauth2('cid', 'csec')
        social.createLinkSession({'twitterClientId': 'body-cid'})
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {CLIENT_ID_HEADER: 'cid', CLIENT_SECRET_HEADER: 'csec'})


class GetLinkSessionTest(MockedHttpTestCase):
    def test_gets_the_session_by_id(self):
        result = profile().getLinkSession({'sessionId': SESSION_ID})
        headers, url, _ = self.sent('get')
        self.assertIn('/profiles/link-sessions/' + SESSION_ID + '?', url)
        self.assertEqual(headers['Profile-Key'], 'PROFILE_KEY')
        self.assertEqual(result, {'status': 'success'})

    def test_does_not_put_the_id_or_profile_key_in_the_query(self):
        profile().getLinkSession({'sessionId': SESSION_ID, 'profileKey': 'CALL_KEY'})
        headers, url, _ = self.sent('get')
        self.assertTrue(url.endswith('?source=pypi'), url)
        self.assertEqual(headers['Profile-Key'], 'CALL_KEY')

    def test_refuses_an_id_that_is_not_a_session_id(self):
        bad_ids = (None, '', SESSION_ID[:-1], SESSION_ID.upper(), SESSION_ID + 'a',
                   '../../user', SESSION_ID[:63] + '/', ' ' + SESSION_ID[1:], 12)
        for bad in bad_ids:
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, 'sessionId must be'):
                    profile().getLinkSession({'sessionId': bad})
        with self.assertRaisesRegex(ValueError, 'sessionId must be'):
            profile().getLinkSession()
        self.requests.get.assert_not_called()

    def test_works_without_a_profile_key(self):
        SocialPost('API_KEY').getLinkSession({'sessionId': SESSION_ID})
        headers, url, _ = self.sent('get')
        self.assertIn('/profiles/link-sessions/' + SESSION_ID, url)
        self.assertNotIn('profile-key', {name.lower() for name in headers})

    def test_drops_a_blank_instance_profile_key(self):
        social = SocialPost('API_KEY')
        social.headers['profile-key'] = '   '
        social.getLinkSession({'sessionId': SESSION_ID})
        headers, _, _ = self.sent('get')
        self.assertNotIn('profile-key', {name.lower() for name in headers})
        self.assertEqual(social.headers['profile-key'], '   ')

    def test_still_sends_the_instance_profile_key(self):
        profile('INSTANCE_KEY').getLinkSession({'sessionId': SESSION_ID})
        headers, _, _ = self.sent('get')
        self.assertEqual(headers['Profile-Key'], 'INSTANCE_KEY')

    def test_refuses_a_bad_profile_key_or_argument(self):
        for bad in ('', None, 'K\nEY'):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, 'profileKey must'):
                    profile().getLinkSession({'sessionId': SESSION_ID, 'profileKey': bad})
        for bad in (SESSION_ID, [SESSION_ID]):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, 'must be a dict'):
                    profile().getLinkSession(bad)
        self.requests.get.assert_not_called()

    def test_sends_the_instance_x_headers(self):
        social = profile().set_twitter_oauth2('cid', 'csec')
        social.getLinkSession({'sessionId': SESSION_ID, 'profileKey': 'CALL_KEY'})
        headers, _, _ = self.sent('get')
        self.assertEqual(x_headers(headers), {CLIENT_ID_HEADER: 'cid', CLIENT_SECRET_HEADER: 'csec'})


class RevokeLinkSessionTest(MockedHttpTestCase):
    def test_deletes_the_session_by_id(self):
        result = profile().revokeLinkSession({'sessionId': SESSION_ID})
        headers, url, body = self.sent('delete')
        self.assertTrue(url.endswith('/profiles/link-sessions/' + SESSION_ID))
        self.assertEqual(headers['Profile-Key'], 'PROFILE_KEY')
        self.assertEqual(body, {'source': 'pypi'})
        self.assertEqual(result, {'status': 'success'})

    def test_profile_key_is_used_for_that_call_only(self):
        social = profile('INSTANCE_KEY')
        social.revokeLinkSession({'sessionId': SESSION_ID, 'profileKey': 'CALL_KEY'})
        headers, _, body = self.sent('delete')
        self.assertEqual(headers['Profile-Key'], 'CALL_KEY')
        self.assertNotIn('profileKey', body)
        self.assertEqual(social.headers['Profile-Key'], 'INSTANCE_KEY')

    def test_works_without_a_profile_key(self):
        SocialPost('API_KEY').revokeLinkSession({'sessionId': SESSION_ID})
        headers, url, _ = self.sent('delete')
        self.assertTrue(url.endswith('/profiles/link-sessions/' + SESSION_ID))
        self.assertNotIn('profile-key', {name.lower() for name in headers})

    def test_refuses_a_malformed_instance_profile_key(self):
        social = SocialPost('API_KEY')
        social.headers['Profile-Key'] = 'KEY\nVALUE'
        with self.assertRaisesRegex(ValueError, 'Profile-Key must'):
            social.revokeLinkSession({'sessionId': SESSION_ID})
        with self.assertRaisesRegex(ValueError, 'Profile-Key must'):
            social.getLinkSession({'sessionId': SESSION_ID})
        self.requests.delete.assert_not_called()
        self.requests.get.assert_not_called()

    def test_sends_the_instance_x_headers(self):
        social = profile().set_twitter_oauth2('cid', 'csec')
        social.revokeLinkSession({'sessionId': SESSION_ID, 'profileKey': 'CALL_KEY'})
        headers, _, _ = self.sent('delete')
        self.assertEqual(x_headers(headers), {CLIENT_ID_HEADER: 'cid', CLIENT_SECRET_HEADER: 'csec'})

    def test_refuses_a_bad_id_or_argument(self):
        with self.assertRaisesRegex(ValueError, 'sessionId must be'):
            profile().revokeLinkSession({'sessionId': '../' + SESSION_ID[3:]})
        with self.assertRaisesRegex(ValueError, 'must be a dict'):
            profile().revokeLinkSession(SESSION_ID)
        self.requests.delete.assert_not_called()
