import unittest
import warnings
from unittest import mock

from ayrshare import SocialPost

CLIENT_ID_HEADER = 'X-Twitter-OAuth2-Client-Id'
CLIENT_SECRET_HEADER = 'X-Twitter-OAuth2-Client-Secret'
API_KEY_HEADER = 'X-Twitter-OAuth1-Api-Key'
API_SECRET_HEADER = 'X-Twitter-OAuth1-Api-Secret'
X_HEADERS = (CLIENT_ID_HEADER, CLIENT_SECRET_HEADER, API_KEY_HEADER, API_SECRET_HEADER)


def x_headers(headers):
    """The X headers in a dict, whatever the case of their names."""
    return {
        name: value for name, value in headers.items()
        if name.lower().startswith('x-twitter-')
    }


def set_oauth1_quietly(social, api_key, api_secret):
    """Call the deprecated setter without printing its DeprecationWarning."""
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', DeprecationWarning)
        return social.set_twitter_byo(api_key, api_secret)


class MockedHttpTestCase(unittest.TestCase):
    """Patches every requests call the SDK makes, so no test reaches the network."""

    def setUp(self):
        patcher = mock.patch('ayrshare.ayrshare.requests')
        self.requests = patcher.start()
        self.addCleanup(patcher.stop)
        for verb in ('get', 'post', 'put', 'delete'):
            getattr(self.requests, verb).return_value.json.return_value = {'status': 'success'}

    def sent(self, verb='post'):
        """The headers, URL and JSON body of the last request made with this verb."""
        call = getattr(self.requests, verb).call_args
        self.assertIsNotNone(call, f'no {verb} request was made')
        args, kwargs = call
        return kwargs['headers'], args[0], kwargs.get('json')

    def assert_no_empty_header(self, headers):
        for name, value in headers.items():
            self.assertIsInstance(value, str, name)
            self.assertNotEqual(value.strip(), '', name)


class SetTwitterOAuth2Test(MockedHttpTestCase):
    def test_sends_both_oauth2_headers(self):
        social = SocialPost('API_KEY').set_twitter_oauth2('client-id', 'client-secret')
        social.post({'post': 'hi', 'platforms': ['twitter']})
        headers, url, _ = self.sent('post')
        self.assertTrue(url.endswith('/post'))
        self.assertEqual(headers[CLIENT_ID_HEADER], 'client-id')
        self.assertEqual(headers[CLIENT_SECRET_HEADER], 'client-secret')
        self.assertEqual(headers['Authorization'], 'Bearer API_KEY')
        self.assertNotIn(API_KEY_HEADER, headers)
        self.assertNotIn(API_SECRET_HEADER, headers)

    def test_headers_reach_every_http_verb(self):
        social = SocialPost('API_KEY').set_twitter_oauth2('cid', 'csec')
        social.history({'platform': 'twitter'})
        social.post({'post': 'hi', 'platforms': ['twitter']})
        social.updatePost({'id': 'abc', 'scheduleDate': '2027-01-01T00:00:00Z'})
        social.delete({'id': 'abc'})
        for verb in ('get', 'post', 'put', 'delete'):
            headers, _, _ = self.sent(verb)
            self.assertEqual(headers[CLIENT_ID_HEADER], 'cid', verb)
            self.assertEqual(headers[CLIENT_SECRET_HEADER], 'csec', verb)

    def test_no_x_headers_by_default(self):
        SocialPost('API_KEY').post({'post': 'hi', 'platforms': ['facebook']})
        headers, _, _ = self.sent('post')
        for name in X_HEADERS:
            self.assertNotIn(name, headers)

    def test_strips_surrounding_whitespace(self):
        social = SocialPost('API_KEY').set_twitter_oauth2('  cid\n', '\tcsec ')
        self.assertEqual(social.headers[CLIENT_ID_HEADER], 'cid')
        self.assertEqual(social.headers[CLIENT_SECRET_HEADER], 'csec')

    def test_rejects_missing_empty_or_non_string_values(self):
        bad_pairs = [
            (None, 'csec'), ('cid', None), (None, None),
            ('', 'csec'), ('cid', ''), ('   ', 'csec'), ('cid', '\n'),
            (123, 'csec'), ('cid', b'csec'), (['cid'], 'csec'),
            ('c id', 'csec'), ('cid', 'top\r\nX-Evil: 1'), ('cid', 'tab\tin'),
            ('cid', 'nul\x00'), ('cid', 'del\x7f'), ('c\u00efd', 'csec'),
        ]
        for client_id, client_secret in bad_pairs:
            social = SocialPost('API_KEY')
            with self.assertRaises(ValueError, msg=repr((client_id, client_secret))):
                social.set_twitter_oauth2(client_id, client_secret)
            self.assertNotIn(CLIENT_ID_HEADER, social.headers)
            self.assertNotIn(CLIENT_SECRET_HEADER, social.headers)

    def test_error_names_the_argument_but_never_the_value(self):
        social = SocialPost('API_KEY')
        with self.assertRaises(ValueError) as caught:
            social.set_twitter_oauth2('super-secret-client-id', '')
        message = str(caught.exception)
        self.assertIn('client_secret', message)
        self.assertNotIn('super-secret-client-id', message)

        # A value of the wrong type stays out of the message too.
        with self.assertRaises(ValueError) as caught:
            social.set_twitter_oauth2('cid', b'super-secret-bytes')
        message = str(caught.exception)
        self.assertIn('client_secret', message)
        self.assertIn('bytes', message)
        self.assertNotIn('super-secret-bytes', message)

        # So does a value with a line break inside it.
        with self.assertRaises(ValueError) as caught:
            social.set_twitter_oauth2('cid', 'super-secret\r\nX-Evil: 1')
        message = str(caught.exception)
        self.assertIn('client_secret', message)
        self.assertNotIn('super-secret', message)

    def test_failed_call_keeps_the_previous_pair(self):
        social = SocialPost('API_KEY').set_twitter_oauth2('cid-a', 'csec-a')
        with self.assertRaises(ValueError):
            social.set_twitter_oauth2('cid-b', None)
        self.assertEqual(social.headers[CLIENT_ID_HEADER], 'cid-a')
        self.assertEqual(social.headers[CLIENT_SECRET_HEADER], 'csec-a')

    def test_setting_again_replaces_the_pair(self):
        social = SocialPost('API_KEY').set_twitter_oauth2('cid-a', 'csec-a')
        social.set_twitter_oauth2('cid-b', 'csec-b')
        self.assertEqual(social.headers[CLIENT_ID_HEADER], 'cid-b')
        self.assertEqual(social.headers[CLIENT_SECRET_HEADER], 'csec-b')

    def test_clear_removes_the_pair_and_is_safe_when_unset(self):
        social = SocialPost('API_KEY')
        self.assertIs(social.clear_twitter_oauth2(), social)
        social.set_twitter_oauth2('cid', 'csec').clear_twitter_oauth2()
        social.post({'post': 'hi', 'platforms': ['facebook']})
        headers, _, _ = self.sent('post')
        self.assertNotIn(CLIENT_ID_HEADER, headers)
        self.assertNotIn(CLIENT_SECRET_HEADER, headers)

    def test_does_not_warn(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            SocialPost('API_KEY').set_twitter_oauth2('cid', 'csec')
        self.assertEqual(caught, [])

    def test_setters_are_chainable(self):
        social = SocialPost('API_KEY')
        self.assertIs(social.set_twitter_oauth2('cid', 'csec'), social)
        self.assertIs(social.setProfileKey('PK').set_twitter_oauth2('cid', 'csec'), social)
        self.assertEqual(social.headers['Profile-Key'], 'PK')

    def test_instances_are_independent(self):
        a = SocialPost('A').set_twitter_oauth2('cid-a', 'csec-a')
        b = SocialPost('B')
        self.assertNotIn(CLIENT_ID_HEADER, b.headers)
        self.assertEqual(a.headers[CLIENT_ID_HEADER], 'cid-a')


class HeaderCaseTest(MockedHttpTestCase):
    def test_clear_removes_headers_set_by_hand_in_any_case(self):
        social = SocialPost('API_KEY')
        social.headers['x-twitter-oauth2-client-id'] = 'cid'
        social.headers['X-TWITTER-OAUTH2-CLIENT-SECRET'] = 'csec'
        social.headers['x-twitter-oauth1-api-key'] = 'ak'
        social.headers['X-Twitter-OAuth1-API-Secret'] = 'as'
        social.clear_twitter_oauth2().clear_twitter_byo()
        self.assertEqual(x_headers(social.headers), {})

    def test_setters_replace_headers_set_by_hand_in_another_case(self):
        social = SocialPost('API_KEY')
        social.headers['x-twitter-oauth2-client-id'] = 'old-cid'
        social.headers['x-twitter-oauth1-api-key'] = 'old-ak'
        social.set_twitter_oauth2('cid', 'csec')
        set_oauth1_quietly(social, 'ak', 'as')
        self.assertEqual(x_headers(social.headers), {
            CLIENT_ID_HEADER: 'cid', CLIENT_SECRET_HEADER: 'csec',
            API_KEY_HEADER: 'ak', API_SECRET_HEADER: 'as',
        })


class BothPairsTest(MockedHttpTestCase):
    def test_both_pairs_set_sends_all_four_headers(self):
        social = SocialPost('API_KEY').set_twitter_oauth2('cid', 'csec')
        set_oauth1_quietly(social, 'ak', 'as')
        social.post({'post': 'hi', 'platforms': ['twitter']})
        headers, _, _ = self.sent('post')
        self.assertEqual(headers[CLIENT_ID_HEADER], 'cid')
        self.assertEqual(headers[CLIENT_SECRET_HEADER], 'csec')
        self.assertEqual(headers[API_KEY_HEADER], 'ak')
        self.assertEqual(headers[API_SECRET_HEADER], 'as')

    def test_each_clear_removes_only_its_own_pair(self):
        social = SocialPost('API_KEY').set_twitter_oauth2('cid', 'csec')
        set_oauth1_quietly(social, 'ak', 'as')
        social.clear_twitter_byo()
        self.assertEqual(social.headers[CLIENT_ID_HEADER], 'cid')
        self.assertNotIn(API_KEY_HEADER, social.headers)

        set_oauth1_quietly(social, 'ak', 'as')
        social.clear_twitter_oauth2()
        self.assertEqual(social.headers[API_KEY_HEADER], 'ak')
        self.assertNotIn(CLIENT_ID_HEADER, social.headers)

    def test_mixed_tenants_clearing_both_pairs_sends_only_the_next_tenants_keys(self):
        social = set_oauth1_quietly(SocialPost('API_KEY'), 'tenant-a-ak', 'tenant-a-as')
        social.clear_twitter_byo().clear_twitter_oauth2()
        social.set_twitter_oauth2('tenant-b-cid', 'tenant-b-csec')
        social.post({'post': 'hi', 'platforms': ['twitter']})
        headers, _, _ = self.sent('post')
        self.assertNotIn(API_KEY_HEADER, headers)
        self.assertNotIn(API_SECRET_HEADER, headers)
        self.assertEqual(headers[CLIENT_ID_HEADER], 'tenant-b-cid')

    def test_moving_from_oauth1_leaves_only_the_oauth2_pair(self):
        social = set_oauth1_quietly(SocialPost('API_KEY'), 'ak', 'as')
        social.clear_twitter_byo().set_twitter_oauth2('cid', 'csec')
        social.post({'post': 'hi', 'platforms': ['twitter']})
        headers, _, _ = self.sent('post')
        self.assertEqual(headers[CLIENT_ID_HEADER], 'cid')
        self.assertNotIn(API_KEY_HEADER, headers)
        self.assertNotIn(API_SECRET_HEADER, headers)


class DeprecatedSetTwitterByoTest(MockedHttpTestCase):
    def test_warns_and_points_at_the_caller(self):
        social = SocialPost('API_KEY')
        with self.assertWarns(DeprecationWarning) as caught:
            social.set_twitter_byo('ak', 'as')
        message = str(caught.warning)
        self.assertIn('set_twitter_oauth2', message)
        self.assertIn('March 31, 2027', message)
        self.assertEqual(caught.filename, __file__)

    def test_still_sends_the_oauth1_headers(self):
        social = set_oauth1_quietly(SocialPost('API_KEY'), 'ak', 'as')
        social.post({'post': 'hi', 'platforms': ['twitter']})
        headers, _, _ = self.sent('post')
        self.assertEqual(headers[API_KEY_HEADER], 'ak')
        self.assertEqual(headers[API_SECRET_HEADER], 'as')
        self.assertNotIn(CLIENT_ID_HEADER, headers)

    def test_empty_or_missing_values_are_not_sent(self):
        for api_key, api_secret in [('', ''), (None, None), ('  ', '\t'), (None, ''), (b'', b' ')]:
            social = set_oauth1_quietly(SocialPost('API_KEY'), api_key, api_secret)
            social.post({'post': 'hi', 'platforms': ['facebook']})
            headers, _, _ = self.sent('post')
            self.assertNotIn(API_KEY_HEADER, headers)
            self.assertNotIn(API_SECRET_HEADER, headers)
            self.assert_no_empty_header(headers)

    def test_half_empty_pair_sends_only_the_non_empty_value(self):
        # Same outcome as 1.3.0, where the API read the empty header as absent.
        social = set_oauth1_quietly(SocialPost('API_KEY'), 'ak', '')
        self.assertEqual(social.headers[API_KEY_HEADER], 'ak')
        self.assertNotIn(API_SECRET_HEADER, social.headers)

    def test_empty_value_replaces_an_earlier_one(self):
        social = set_oauth1_quietly(SocialPost('API_KEY'), 'ak', 'as')
        set_oauth1_quietly(social, '', '')
        self.assertNotIn(API_KEY_HEADER, social.headers)
        self.assertNotIn(API_SECRET_HEADER, social.headers)

    def test_bytes_values_are_still_sent(self):
        # 1.3.0 passed bytes through to requests, which sends them as they are.
        social = set_oauth1_quietly(SocialPost('API_KEY'), b'ak', b' as ')
        self.assertEqual(social.headers[API_KEY_HEADER], b'ak')
        self.assertEqual(social.headers[API_SECRET_HEADER], b'as')

    def test_other_values_pass_through_unchanged(self):
        # As in 1.3.0: requests, not the SDK, rejects them when a request is sent.
        social = set_oauth1_quietly(SocialPost('API_KEY'), 123, 'as')
        self.assertEqual(social.headers[API_KEY_HEADER], 123)

    def test_strips_surrounding_whitespace(self):
        social = set_oauth1_quietly(SocialPost('API_KEY'), ' ak ', 'as\n')
        self.assertEqual(social.headers[API_KEY_HEADER], 'ak')
        self.assertEqual(social.headers[API_SECRET_HEADER], 'as')

    def test_clear_twitter_byo_does_not_warn(self):
        social = SocialPost('API_KEY')
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            social.clear_twitter_byo()
            social.clear_twitter_oauth2()
        self.assertEqual(caught, [])


class GenerateJWTTest(MockedHttpTestCase):
    def body(self, **extra):
        data = {'domain': 'acme', 'privateKey': 'pk', 'profileKey': 'PROFILE'}
        data.update(extra)
        return data

    def test_instance_headers_are_sent_when_the_body_has_no_x_keys(self):
        social = SocialPost('API_KEY').set_twitter_oauth2('cid', 'csec')
        social.generateJWT(self.body())
        headers, url, _ = self.sent('post')
        self.assertTrue(url.endswith('/profiles/generateJWT'))
        self.assertEqual(headers[CLIENT_ID_HEADER], 'cid')
        self.assertEqual(headers[CLIENT_SECRET_HEADER], 'csec')

    def test_body_client_pair_leaves_x_headers_off_that_call_only(self):
        social = SocialPost('API_KEY').setProfileKey('PK').set_twitter_oauth2('cid', 'csec')
        social.generateJWT(self.body(twitterClientId='body-cid', twitterClientSecret='body-csec'))
        headers, _, payload = self.sent('post')
        for name in X_HEADERS:
            self.assertNotIn(name, headers)
        self.assertEqual(headers['Authorization'], 'Bearer API_KEY')
        # The body names the profile, so the instance's Profile-Key stays off too.
        self.assertNotIn('Profile-Key', headers)
        self.assertEqual(payload['twitterClientId'], 'body-cid')
        self.assertEqual(payload['twitterClientSecret'], 'body-csec')

        # The instance keeps its pair and Profile-Key for later requests.
        self.assertEqual(social.headers[CLIENT_ID_HEADER], 'cid')
        social.post({'post': 'hi', 'platforms': ['twitter']})
        headers, _, _ = self.sent('post')
        self.assertEqual(headers[CLIENT_ID_HEADER], 'cid')
        self.assertEqual(headers['Profile-Key'], 'PK')

    def test_body_client_pair_keeps_a_complete_api_key_header_pair(self):
        # The API uses the body Client ID pair, or the API Key pair when it
        # can't link with OAuth 2.0, as 1.3.0 would have sent it. Only the
        # competing header Client ID pair is left off.
        social = SocialPost('API_KEY').set_twitter_oauth2('cid', 'csec')
        set_oauth1_quietly(social, 'ak', 'as')
        social.generateJWT(self.body(twitterClientId='body-cid', twitterClientSecret='body-csec'))
        headers, _, _ = self.sent('post')
        self.assertNotIn(CLIENT_ID_HEADER, headers)
        self.assertNotIn(CLIENT_SECRET_HEADER, headers)
        self.assertEqual(headers[API_KEY_HEADER], 'ak')
        self.assertEqual(headers[API_SECRET_HEADER], 'as')
        self.assertEqual(social.headers[CLIENT_ID_HEADER], 'cid')

    def test_body_client_pair_keeps_api_key_headers_set_by_hand_in_any_case(self):
        social = SocialPost('API_KEY')
        social.headers['x-twitter-oauth1-api-key'] = 'ak'
        social.headers['X-TWITTER-OAUTH1-API-SECRET'] = 'as'
        social.headers['X-Twitter-OAuth1-Access-Token'] = 'at'
        social.generateJWT(self.body(twitterClientId='body-cid', twitterClientSecret='body-csec'))
        headers, _, _ = self.sent('post')
        self.assertEqual(headers['x-twitter-oauth1-api-key'], 'ak')
        self.assertEqual(headers['X-TWITTER-OAUTH1-API-SECRET'], 'as')
        self.assertEqual(headers['X-Twitter-OAuth1-Access-Token'], 'at')

    def test_body_client_pair_drops_half_an_api_key_header_pair(self):
        # Half a pair would make the API refuse the link, so it goes too.
        social = SocialPost('API_KEY')
        set_oauth1_quietly(social, 'ak', '')
        social.generateJWT(self.body(twitterClientId='body-cid', twitterClientSecret='body-csec'))
        headers, _, _ = self.sent('post')
        self.assertNotIn(API_KEY_HEADER, headers)
        self.assertEqual(social.headers[API_KEY_HEADER], 'ak')

    def test_body_api_key_pair_keeps_the_instance_oauth2_headers(self):
        # Only the API Key header pair would make the API refuse the call
        # (error 434), so only it is left off. The API prefers the header
        # Client ID pair, so the link uses OAuth 2.0, which outlives OAuth 1.0a.
        social = SocialPost('API_KEY').set_twitter_oauth2('cid', 'csec')
        set_oauth1_quietly(social, 'ak', 'as')
        social.generateJWT(self.body(twitterApiKey='body-ak', twitterApiSecret='body-as'))
        headers, _, payload = self.sent('post')
        self.assertEqual(x_headers(headers), {CLIENT_ID_HEADER: 'cid', CLIENT_SECRET_HEADER: 'csec'})
        self.assertEqual(payload['twitterApiKey'], 'body-ak')
        self.assertEqual(social.headers[API_KEY_HEADER], 'ak')

    def test_body_api_key_pair_leaves_the_api_key_headers_off(self):
        social = SocialPost('API_KEY')
        set_oauth1_quietly(social, 'ak', 'as')
        social.headers['X-Twitter-OAuth1-Access-Token'] = 'at'
        social.generateJWT(self.body(twitterApiKey='body-ak', twitterApiSecret='body-as'))
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {})

    def test_body_api_key_pair_keeps_oauth2_headers_set_by_hand_in_any_case(self):
        social = SocialPost('API_KEY')
        social.headers['x-twitter-oauth2-client-id'] = 'cid'
        social.headers['X-TWITTER-OAUTH2-CLIENT-SECRET'] = 'csec'
        social.headers['x-twitter-oauth1-api-key'] = 'ak'
        social.headers['X-TWITTER-OAUTH1-API-SECRET'] = 'as'
        social.generateJWT(self.body(twitterApiKey='body-ak', twitterApiSecret='body-as'))
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {'x-twitter-oauth2-client-id': 'cid',
                                              'X-TWITTER-OAUTH2-CLIENT-SECRET': 'csec'})

    def test_body_api_key_pair_drops_half_a_client_id_header_pair(self):
        # Half a pair would make the API refuse the link, so it goes too.
        social = SocialPost('API_KEY')
        social.headers[CLIENT_ID_HEADER] = 'cid'
        social.generateJWT(self.body(twitterApiKey='body-ak', twitterApiSecret='body-as'))
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {})
        self.assertEqual(social.headers[CLIENT_ID_HEADER], 'cid')

    def test_both_body_pairs_leave_every_x_header_off(self):
        social = SocialPost('API_KEY').set_twitter_oauth2('cid', 'csec')
        set_oauth1_quietly(social, 'ak', 'as')
        social.generateJWT(self.body(twitterClientId='body-cid', twitterClientSecret='body-csec',
                                     twitterApiKey='body-ak', twitterApiSecret='body-as'))
        headers, _, _ = self.sent('post')
        for name in X_HEADERS:
            self.assertNotIn(name, headers)

    def test_half_body_pair_keeps_the_headers(self):
        social = SocialPost('API_KEY').set_twitter_oauth2('cid', 'csec')
        for extra in ({'twitterClientId': 'body-cid'}, {'twitterApiSecret': 'body-as'},
                      {'twitterClientId': 'body-cid', 'twitterClientSecret': ''}):
            social.generateJWT(self.body(**extra))
            headers, _, _ = self.sent('post')
            self.assertEqual(headers[CLIENT_ID_HEADER], 'cid', extra)

    def test_no_body_keeps_the_headers(self):
        social = SocialPost('API_KEY').set_twitter_oauth2('cid', 'csec')
        social.generateJWT()
        headers, _, _ = self.sent('post')
        self.assertEqual(headers[CLIENT_ID_HEADER], 'cid')

    def test_x_headers_set_by_hand_in_any_case_are_left_off(self):
        social = SocialPost('API_KEY')
        social.headers['x-twitter-oauth2-client-id'] = 'cid'
        social.headers['X-TWITTER-OAUTH2-CLIENT-SECRET'] = 'csec'
        social.headers['X-Twitter-OAuth1-Access-Token'] = 'at'
        social.headers['X-Twitter-OAuth1-Access-Token-Secret'] = 'ats'
        social.generateJWT(self.body(twitterClientId='body-cid', twitterClientSecret='body-csec'))
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {})
        self.assertIn('x-twitter-oauth2-client-id', social.headers)


class GenerateJWTProfileKeyTest(MockedHttpTestCase):
    def test_body_profile_key_leaves_the_instance_profile_key_off_that_call_only(self):
        social = SocialPost('API_KEY').setProfileKey('INSTANCE_KEY')
        social.generateJWT({'profileKey': 'BODY_KEY', 'domain': 'd'})
        headers, _, body = self.sent('post')
        self.assertNotIn('profile-key', {name.lower() for name in headers})
        self.assertEqual(body['profileKey'], 'BODY_KEY')
        self.assertEqual(social.headers['Profile-Key'], 'INSTANCE_KEY')

    def test_other_body_spellings_and_header_case_count_too(self):
        for field in ('profileKeys', 'profilekey', 'profilekeys'):
            with self.subTest(field=field):
                social = SocialPost('API_KEY')
                social.headers['profile-key'] = 'INSTANCE_KEY'
                social.generateJWT({field: 'BODY_KEY'})
                headers, _, _ = self.sent('post')
                self.assertNotIn('profile-key', {name.lower() for name in headers})

    def test_instance_profile_key_is_kept_without_a_body_profile_key(self):
        for data in (None, {'domain': 'd'}, {'profileKey': ''}, {'profileKey': None}):
            with self.subTest(data=data):
                SocialPost('API_KEY').setProfileKey('INSTANCE_KEY').generateJWT(data)
                headers, _, _ = self.sent('post')
                self.assertEqual(headers['Profile-Key'], 'INSTANCE_KEY')

    def test_x_header_rule_still_applies_with_a_body_profile_key(self):
        social = SocialPost('API_KEY').setProfileKey('INSTANCE_KEY').set_twitter_oauth2('cid', 'csec')
        social.generateJWT({'profileKey': 'BODY_KEY'})
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {CLIENT_ID_HEADER: 'cid', CLIENT_SECRET_HEADER: 'csec'})
        social.generateJWT({'profileKey': 'BODY_KEY', 'twitterClientId': 'b', 'twitterClientSecret': 'c'})
        headers, _, _ = self.sent('post')
        self.assertEqual(x_headers(headers), {})


if __name__ == '__main__':
    unittest.main()
