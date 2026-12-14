import json
from datetime import datetime
from functools import wraps
from unittest.mock import patch
from urllib.parse import quote

from moto import mock_aws

from .. import TstFunction


def mock_delay_decorator(*args, **kwargs):  # noqa: ARG001 unused-argument
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            return f(*args, **kwargs)

        return decorated_function

    return decorator


@mock_aws
@patch('common_lambdas.config._Config.current_standard_datetime', datetime.fromisoformat('2024-11-08T23:59:59+00:00'))
@patch('cc_common.config._Config.current_standard_datetime', datetime.fromisoformat('2024-11-08T23:59:59+00:00'))
class TestPublicQueryProviders(TstFunction):
    def _when_jurisdiction_is_live_in_compact(self, jurisdiction):
        self.test_data_generator.put_default_compact_configuration_in_configuration_table(
            value_overrides={
                'compactAbbr': 'psypact',
                'configuredStates': [{'postalAbbreviation': jurisdiction, 'isLive': True}],
            }
        )

    def test_public_query_by_provider_id_returns_public_allowed_fields(self):
        self._load_provider_data()

        from handlers.public_lookup import public_query_providers

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact'}
        event['body'] = json.dumps({'query': {'providerId': '89a6377e-c3a5-40e5-bca5-317ec854c570'}})

        resp = public_query_providers(event, self.mock_context)

        self.assertEqual(200, resp['statusCode'])

        expected_provider = self._expected_provider_response('../common/tests/resources/api/provider-response.json')
        # we do not return the following fields for the public endpoint
        expected_provider.pop('birthMonthDay')
        expected_provider.pop('compactConnectRegisteredEmailAddress')
        expected_provider.pop('dateOfExpiration')
        expected_provider.pop('jurisdictionUploadedLicenseStatus', None)
        expected_provider.pop('jurisdictionUploadedCompactEligibility', None)
        expected_provider.pop('militaryStatus')

        body = json.loads(resp['body'])
        self.assertEqual(
            {
                'providers': [expected_provider],
                'pagination': {'pageSize': 100, 'lastKey': None, 'prevLastKey': None},
                'query': {'providerId': '89a6377e-c3a5-40e5-bca5-317ec854c570'},
            },
            body,
        )

    def test_public_query_providers_updated_sorting(self):
        from handlers.public_lookup import public_query_providers

        self._when_jurisdiction_is_live_in_compact(jurisdiction='oh')

        # 20 providers, 10 with licenses in oh, 10 with privileges in oh
        self._generate_providers(home='ne', privilege_jurisdiction='oh', start_serial=9999)
        self._generate_providers(home='oh', privilege_jurisdiction='ne', start_serial=9899)

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact'}
        event['body'] = json.dumps(
            {'sorting': {'key': 'dateOfUpdate'}, 'query': {'jurisdiction': 'oh'}, 'pagination': {'pageSize': 10}},
        )

        resp = public_query_providers(event, self.mock_context)

        self.assertEqual(200, resp['statusCode'])

        body = json.loads(resp['body'])
        self.assertEqual(10, len(body['providers']))
        self.assertEqual({'providers', 'pagination', 'query', 'sorting'}, body.keys())
        self.assertIsInstance(body['pagination']['lastKey'], str)
        # Check we're actually sorted
        dates_of_update = [provider['dateOfUpdate'] for provider in body['providers']]
        self.assertListEqual(sorted(dates_of_update), dates_of_update)

    def test_public_query_providers_updated_sorting_only_returns_matching_providers_which_have_any_privileges(self):
        """Tests that the public endpoint only returns providers with privileges."""
        from handlers.public_lookup import public_query_providers

        self._when_jurisdiction_is_live_in_compact(jurisdiction='oh')

        # 30 providers:
        # - 10 with licenses in oh and which have privileges
        # - 10 with privileges in oh
        # - 10 with licenses in oh, but which have no privileges
        # We expect only 20 of the 30 to be returned, as we do not return providers which don't have any privileges
        self._generate_providers(home='oh', privilege_jurisdiction='ne', start_serial=9999)
        self._generate_providers(home='ne', privilege_jurisdiction='oh', start_serial=9899)
        self._generate_providers(home='oh', privilege_jurisdiction=None, start_serial=9899)

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact'}
        event['body'] = json.dumps(
            {'sorting': {'key': 'dateOfUpdate'}, 'query': {'jurisdiction': 'oh'}, 'pagination': {'pageSize': 20}},
        )

        resp = public_query_providers(event, self.mock_context)

        self.assertEqual(200, resp['statusCode'])

        body = json.loads(resp['body'])
        self.assertEqual(20, len(body['providers']))
        # Check we're actually sorted
        dates_of_update = [provider['dateOfUpdate'] for provider in body['providers']]
        self.assertListEqual(sorted(dates_of_update), dates_of_update)

    def test_public_query_providers_family_name_sorting(self):
        from handlers.public_lookup import public_query_providers

        self._when_jurisdiction_is_live_in_compact(jurisdiction='oh')

        # 20 providers, 10 with licenses in oh, 10 with privileges in oh
        # We'll force the first 10 names, to be a set of values we know are challenging characters
        names = [
            ('山田', '1'),
            ('後藤', '2'),
            ('清水', '3'),
            ('近藤', '4'),
            ('Anderson', '5'),
            ('Bañuelos', '6'),
            ('de la Fuente', '7'),
            ('Dennis', '8'),
            ('Figueroa', '9'),
            ('Frías', '10'),
        ]
        self._generate_providers(home='ne', privilege_jurisdiction='oh', start_serial=9999, names=names)
        # We'll leave the last 10 names to be randomly generated to let the Faker data set come up with some
        # interesting values, to leave the door open to identify new edge cases.
        self._generate_providers(home='oh', privilege_jurisdiction='ne', start_serial=9899)

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact'}
        event['body'] = json.dumps(
            {'sorting': {'key': 'familyName'}, 'query': {'jurisdiction': 'oh'}, 'pagination': {'pageSize': 10}},
        )

        resp = public_query_providers(event, self.mock_context)

        self.assertEqual(200, resp['statusCode'])

        body = json.loads(resp['body'])
        self.assertEqual(10, len(body['providers']))
        self.assertEqual({'providers', 'pagination', 'query', 'sorting'}, body.keys())
        self.assertEqual({'key': 'familyName', 'direction': 'ascending'}, body['sorting'])
        self.assertIsInstance(body['pagination']['lastKey'], str)
        # Check we're actually sorted
        family_names = [provider['familyName'].lower() for provider in body['providers']]
        self.assertListEqual(sorted(family_names, key=quote), family_names)

    def test_public_query_providers_by_family_name(self):
        from handlers.public_lookup import public_query_providers

        self._when_jurisdiction_is_live_in_compact(jurisdiction='oh')

        # 10 providers, licenses in oh, and privileges in ne, including a Tess and Ted Testerly
        self._generate_providers(
            home='oh',
            privilege_jurisdiction='ne',
            start_serial=9999,
            names=(('Testerly', 'Tess'), ('Testerly', 'Ted')),
        )

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact'}
        event['body'] = json.dumps(
            {
                'sorting': {'key': 'familyName'},
                'query': {'jurisdiction': 'oh', 'familyName': 'Testerly'},
                'pagination': {'pageSize': 10},
            },
        )

        resp = public_query_providers(event, self.mock_context)

        self.assertEqual(200, resp['statusCode'])

        body = json.loads(resp['body'])
        self.assertEqual(2, len(body['providers']))

    def test_public_query_returns_empty_results_if_jurisdiction_is_not_live(self):
        from handlers.public_lookup import public_query_providers

        # 10 providers from ohio, but ohio is not live in the system, so we should return without querying
        # for providers
        self._generate_providers(
            home='oh',
            privilege_jurisdiction='ne',
            start_serial=9999,
            names=(('Testerly', 'Tess'), ('Testerly', 'Ted')),
        )

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact'}
        event['body'] = json.dumps(
            {
                'sorting': {'key': 'familyName'},
                'query': {'jurisdiction': 'oh', 'familyName': 'Testerly'},
                'pagination': {'pageSize': 10},
            },
        )

        resp = public_query_providers(event, self.mock_context)

        self.assertEqual(200, resp['statusCode'])

        body = json.loads(resp['body'])
        self.assertEqual(
            {
                'pagination': {'pageSize': 10},
                'providers': [],
                'query': {'familyName': 'Testerly', 'jurisdiction': 'oh'},
                'sorting': {'key': 'familyName'},
            },
            body,
        )

    def test_public_query_providers_by_family_name_filters_providers_without_privileges(self):
        from handlers.public_lookup import public_query_providers

        self._when_jurisdiction_is_live_in_compact(jurisdiction='oh')

        # 10 providers, licenses in oh, and privileges in ne, including a Tess and Ted Testerly
        self._generate_providers(
            home='oh',
            privilege_jurisdiction='ne',
            start_serial=9999,
            names=(('Testerly', 'Tess'), ('Testerly', 'Ted')),
        )
        # 10 more providers without privileges, licenses in oh, and privileges in ne, including a Tess and Ted Testerly
        self._generate_providers(
            home='oh',
            privilege_jurisdiction=None,
            start_serial=9999,
            names=(('Testerly', 'Tess'), ('Testerly', 'Ted')),
        )

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact'}
        event['body'] = json.dumps(
            {
                'sorting': {'key': 'familyName'},
                'query': {'jurisdiction': 'oh', 'familyName': 'Testerly'},
                'pagination': {'pageSize': 10},
            },
        )

        resp = public_query_providers(event, self.mock_context)

        self.assertEqual(200, resp['statusCode'])

        body = json.loads(resp['body'])
        self.assertEqual(2, len(body['providers']))

    def test_public_query_providers_given_name_only_not_allowed(self):
        from handlers.public_lookup import public_query_providers

        self._when_jurisdiction_is_live_in_compact(jurisdiction='oh')

        # 10 providers, licenses in oh, and privileges in ne, including a Tess and Ted Testerly
        self._generate_providers(
            home='oh',
            privilege_jurisdiction='ne',
            start_serial=9999,
            names=(('Testerly', 'Tess'), ('Testerly', 'Ted')),
        )

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact'}
        event['body'] = json.dumps(
            {
                'sorting': {'key': 'familyName'},
                'query': {'jurisdiction': 'oh', 'givenName': 'Tess'},
                'pagination': {'pageSize': 10},
            },
        )

        resp = public_query_providers(event, self.mock_context)

        self.assertEqual(400, resp['statusCode'])

    def test_query_providers_default_sorting(self):
        """If sorting is not specified, familyName is default"""
        from handlers.public_lookup import public_query_providers

        self._when_jurisdiction_is_live_in_compact(jurisdiction='oh')

        # 20 providers, 10 with licenses in oh, 10 with privileges in oh
        self._generate_providers(home='ne', privilege_jurisdiction='oh', start_serial=9999)
        self._generate_providers(home='oh', privilege_jurisdiction='ne', start_serial=9899)

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact'}
        event['body'] = json.dumps({'query': {}})

        resp = public_query_providers(event, self.mock_context)

        self.assertEqual(200, resp['statusCode'])

        body = json.loads(resp['body'])
        self.assertEqual(20, len(body['providers']))
        self.assertEqual({'providers', 'pagination', 'query', 'sorting'}, body.keys())
        self.assertEqual({'key': 'familyName', 'direction': 'ascending'}, body['sorting'])
        self.assertIsNone(body['pagination']['lastKey'])
        # Check we're actually sorted
        family_names = [provider['familyName'].lower() for provider in body['providers']]
        self.assertListEqual(sorted(family_names, key=quote), family_names)

    def test_public_query_providers_invalid_sorting(self):
        from handlers.public_lookup import public_query_providers

        self._when_jurisdiction_is_live_in_compact(jurisdiction='oh')

        # 20 providers, 10 with licenses in oh, 10 with privileges in oh
        self._generate_providers(home='ne', privilege_jurisdiction='oh', start_serial=9999)
        self._generate_providers(home='oh', privilege_jurisdiction='ne', start_serial=9899)

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact'}
        event['body'] = json.dumps({'query': {'jurisdiction': 'oh'}, 'sorting': {'key': 'invalid'}})

        resp = public_query_providers(event, self.mock_context)

        # Should reject the query, with 400
        self.assertEqual(400, resp['statusCode'])

    def test_public_query_providers_strips_whitespace_from_query_fields(self):
        """Test that whitespace is stripped from multiple fields simultaneously."""
        from handlers.public_lookup import public_query_providers

        self._when_jurisdiction_is_live_in_compact(jurisdiction='oh')

        # Create providers with known names for testing
        self._generate_providers(
            home='oh',
            privilege_jurisdiction='ne',
            start_serial=9999,
            names=(('Testerly', 'Tess'), ('Testerly', 'Ted')),
        )

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact'}

        # Test multiple fields with whitespace
        event['body'] = json.dumps(
            {
                'query': {
                    'givenName': '  Ted  ',
                    'familyName': '  Testerly  ',
                    'jurisdiction': '  oh  ',
                },
                'pagination': {'pageSize': 10},
            }
        )

        resp = public_query_providers(event, self.mock_context)
        self.assertEqual(200, resp['statusCode'])

        body = json.loads(resp['body'])
        self.assertEqual(1, len(body['providers']))  # Should find Ted Testerly
        found_provider = body['providers'][0]
        self.assertEqual('Ted', found_provider['givenName'])
        self.assertEqual('Testerly', found_provider['familyName'])


@mock_aws
@patch('cc_common.utils.delayed_function', mock_delay_decorator)
@patch('cc_common.config._Config.current_standard_datetime', datetime.fromisoformat('2024-11-08T23:59:59+00:00'))
class TestPublicGetProvider(TstFunction):
    @staticmethod
    def _get_sensitive_hash():
        with open('../common/tests/resources/dynamo/license-update.json') as f:
            sk = json.load(f)['sk']
        # The actual sensitive part is the hash at the end of the key
        return sk.split('/')[-1]

    def test_public_get_provider_response_with_expected_fields_filtered(self):
        self._load_provider_data()
        self.test_data_generator.put_default_jurisdiction_configuration_in_configuration_table(
            {'compact': 'psypact', 'postalAbbreviation': 'oh', 'jurisdictionName': 'Ohio'}
        )

        from handlers.public_lookup import public_get_provider

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact', 'providerId': '89a6377e-c3a5-40e5-bca5-317ec854c570'}
        event['queryStringParameters'] = None

        resp = public_get_provider(event, self.mock_context)

        self.assertEqual(200, resp['statusCode'])
        provider_data = json.loads(resp['body'])

        expected_provider = self._expected_provider_response(
            '../common/tests/resources/api/provider-detail-response.json'
        )
        # we do not return the following fields from the public endpoint
        expected_provider.pop('ssnLastFour')
        expected_provider.pop('dateOfBirth')
        expected_provider.pop('birthMonthDay')
        expected_provider.pop('compactConnectRegisteredEmailAddress')
        expected_provider.pop('militaryAffiliations')
        expected_provider['licenses'] = [
            {
                'compact': 'psypact',
                'compactEligibility': 'eligible',
                'dateOfExpiration': '2025-04-04',
                'jurisdiction': 'oh',
                'licenseNumber': 'A0608337260',
                'licenseStatus': 'active',
                'licenseType': 'psychologist',
                'type': 'license',
            }
        ]
        expected_provider['privileges'][0].pop('attestations', None)
        expected_provider['privileges'][0].pop('compactTransactionId', None)
        expected_provider['privileges'][0].pop('adverseActions', None)
        expected_provider['privileges'][0].pop('investigations')
        expected_provider.pop('dateOfExpiration')
        expected_provider.pop('jurisdictionUploadedLicenseStatus', None)
        expected_provider.pop('jurisdictionUploadedCompactEligibility', None)
        expected_provider.pop('militaryStatus')
        expected_provider.pop('militaryStatusNote')

        self.assertEqual(expected_provider, provider_data)

        # The sk for a license-update record is sensitive so we'll do an extra, pretty broad, check just to make sure
        # we guard against future changes that might accidentally send the key out via the API. See discussion on
        # key generation in the LicenseUpdateRecordSchema for details.
        sensitive_hash = self._get_sensitive_hash()
        self.assertNotIn(sensitive_hash, resp['body'])

    def test_public_get_provider_omits_licenses_from_jurisdictions_that_are_not_data_live(self):
        self._load_provider_data()
        self.test_data_generator.put_default_jurisdiction_configuration_in_configuration_table(
            {'compact': 'psypact', 'postalAbbreviation': 'oh', 'jurisdictionName': 'Ohio'}
        )
        with open('../common/tests/resources/dynamo/license.json') as f:
            hidden_license = json.load(f)
        hidden_license['jurisdiction'] = 'ky'
        hidden_license['sk'] = 'psypact#PROVIDER#license/ky/psych#'
        hidden_license['licenseNumber'] = 'KY-HIDDEN'
        self._provider_table.put_item(Item=hidden_license)

        from handlers.public_lookup import public_get_provider

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)
        del event['requestContext']['authorizer']
        event['pathParameters'] = {'compact': 'psypact', 'providerId': '89a6377e-c3a5-40e5-bca5-317ec854c570'}
        event['queryStringParameters'] = None

        resp = public_get_provider(event, self.mock_context)

        self.assertEqual(200, resp['statusCode'])
        jurisdictions = {license_record['jurisdiction'] for license_record in json.loads(resp['body'])['licenses']}
        self.assertEqual({'oh'}, jurisdictions)

    def test_public_get_provider_missing_provider_id(self):
        from handlers.public_lookup import public_get_provider

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        # providerId _should_ be included in these pathParameters. We're leaving it out for this test.
        event['pathParameters'] = {'compact': 'psypact'}
        event['queryStringParameters'] = None

        resp = public_get_provider(event, self.mock_context)

        self.assertEqual(400, resp['statusCode'])

    def test_public_get_provider_does_not_return_provider_if_they_do_not_have_privileges(self):
        from handlers.public_lookup import public_get_provider

        # add provider without any privileges
        test_provider = self.test_data_generator.put_default_provider_record_in_provider_table(
            value_overrides={'privilegeJurisdictions': set()}
        )
        self.test_data_generator.put_default_license_record_in_provider_table()

        with open('../common/tests/resources/api-event.json') as f:
            event = json.load(f)

        # public endpoint does not have authorizer
        del event['requestContext']['authorizer']
        # Searching for provider by id
        event['pathParameters'] = {'compact': 'psypact', 'providerId': test_provider.providerId}
        event['queryStringParameters'] = None

        resp = public_get_provider(event, self.mock_context)

        self.assertEqual(404, resp['statusCode'])
        self.assertEqual({'message': 'Provider not found'}, json.loads(resp['body']))
