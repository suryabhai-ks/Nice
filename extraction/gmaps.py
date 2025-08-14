import os
import asyncio
import aiohttp
import json
from typing import Optional, Dict, Any, List
from config import Config


class GoogleMapsClient:
    """Google Maps Geocoding API client for extracting address abbreviations"""

    def __init__(self, max_concurrent_requests: int = None):
        """Initialize the Google Maps client with concurrency control"""
        # Use config default if not provided
        max_requests = max_concurrent_requests or Config.MAX_CONCURRENT_REQUESTS
        self.semaphore = asyncio.Semaphore(max_requests)
        self.api_key = Config.get_google_maps_api_key()
        self.base_url = "https://maps.googleapis.com/maps/api/geocode/json"

    async def get_abbreviations_from_components_async(
        self, extracted_components: Dict[str, Any]
    ) -> Optional[Dict[str, Optional[str]]]:
        """
        Build a geocoding query from LLM components and fetch completion info.
        Returns a structured dict with city_name, abbreviation, complete_address.

        Args:
            extracted_components: Dictionary with LLM extracted components

        Returns:
            Dict like { 'city_name': str|None, 'abbreviation': str|None, 'complete_address': str|None }
        """
        if not extracted_components:
            return None

        # Build search query from LLM extracted components
        query_parts = []

        # Prefer building name to help disambiguate
        if extracted_components.get('building'):
            query_parts.append(extracted_components['building'])

        # Add street information
        if extracted_components.get('street_number'):
            query_parts.append(extracted_components['street_number'])
        if extracted_components.get('street_name'):
            query_parts.append(extracted_components['street_name'])

        # Add ward/district information
        if extracted_components.get('ward_or_district'):
            query_parts.append(extracted_components['ward_or_district'])

        # Country hint for better geocoding
        query_parts.append('Vietnam')

        # Construct search query
        search_query = ', '.join([p for p in query_parts if p])

        if not search_query or search_query == 'Vietnam':
            return None

        # Call geocoding API with constructed query
        return await self._geocode_and_extract_abbreviations(search_query)

    async def _geocode_and_extract_abbreviations(
        self, search_query: str
    ) -> Optional[Dict[str, Optional[str]]]:
        """
        Internal method to call geocoding API and extract abbreviations

        Args:
            search_query: The query to send to geocoding API

        Returns:
            Dictionary mapping location entities to their abbreviations
        """
        async with self.semaphore:
            try:
                params = {
                    'address': search_query,
                    'key': self.api_key,
                    'language': 'vi',  # Vietnamese language
                    'region': 'vn'     # Vietnam region
                }

                async with aiohttp.ClientSession() as session:
                    async with session.get(self.base_url, params=params) as response:
                        if response.status == 200:
                            data = await response.json()
                            return self._extract_abbreviations(data, search_query)
                        else:
                            print(f"Google Maps API error {response.status} for query: {search_query}")
                            return None

            except Exception as e:
                print(f"Error getting abbreviations for query '{search_query}': {str(e)}")
                return None

    def _extract_abbreviations(
        self, api_response: Dict[str, Any], search_query: str
    ) -> Dict[str, Optional[str]]:
        """
        Extract city, district, ward names and abbreviations from Google Maps API response.
        Only show name and abbreviation if type matches official list; otherwise, set both to None.
        """
        result_data: Dict[str, Optional[str]] = {
            'city_name': None,
            'city_abbreviation': None,
            'district_name': None,
            'district_abbreviation': None,
            'ward_name': None,
            'ward_abbreviation': None,
            'complete_address': None,
        }

        if api_response.get('status') != 'OK' or not api_response.get('results'):
            return result_data

        try:
            result = api_response['results'][0]
            result_data['complete_address'] = result.get('formatted_address')
            components = result.get('address_components', [])

            valid_cities = [
                'Thành phố Hà Nội', 'Thành phố Hồ Chí Minh', 'Thủ đô Hà Nội',
            ]
            valid_districts = [
                'Quận 1', 'Quận 3', 'Quận 7', 'Quận Hoàn Kiếm', 'Quận Cầu Giấy',
            ]
            valid_wards = [
                'Phường Bến Nghé', 'Phường Mễ Trì',
                # Add all valid Vietnamese ward/commune names here
            ]
            city_type_abbrev_map = {'Thành phố': 'Tp', 'Tỉnh': 'Tp', 'Thủ đô': 'Tp'}
            district_type_abbrev_map = {'Quận': 'Q', 'Huyện': 'H', 'Thị xã': 'Tx'}
            ward_type_abbrev_map = {'Phường': 'P', 'Xã': 'X', 'Thị trấn': 'TT'}

            def extract_type_and_abbrev(long_name, type_map, valid_list):
                # Only allow exact matches from whitelist, regardless of type keyword
                if long_name in valid_list:
                    # Find the type keyword for abbreviation
                    for t in type_map:
                        if t in long_name:
                            return long_name, type_map[t]
                    # If no type keyword, still return name, None
                    return long_name, None
                return None, None

            for component in components:
                types = component.get('types', [])
                long_name = component.get('long_name')

                # City/Province
                if 'administrative_area_level_1' in types:
                    name, abbr = extract_type_and_abbrev(long_name, city_type_abbrev_map, valid_cities)
                    result_data['city_name'] = name
                    result_data['city_abbreviation'] = abbr

                # District
                if 'administrative_area_level_2' in types:
                    name, abbr = extract_type_and_abbrev(long_name, district_type_abbrev_map, valid_districts)
                    result_data['district_name'] = name
                    result_data['district_abbreviation'] = abbr

                # Ward/Commune
                if 'administrative_area_level_3' in types or 'sublocality_level_1' in types:
                    name, abbr = extract_type_and_abbrev(long_name, ward_type_abbrev_map, valid_wards)
                    result_data['ward_name'] = name
                    result_data['ward_abbreviation'] = abbr

        except Exception as e:
            print(f"Error extracting city/district/ward info: {str(e)}")

        return result_data

    async def get_abbreviations_from_components_batch_async(
        self, extracted_components_list: List[Optional[Dict[str, Any]]]
    ) -> List[Optional[Dict[str, Optional[str]]]]:
        """
        Get abbreviations for multiple LLM extracted components concurrently (Two-stage process)

        Args:
            extracted_components_list: List of LLM extracted component dictionaries

        Returns:
            List of abbreviation dictionaries (same order as input)
        """
        tasks = []
        for components in extracted_components_list:
            if components:
                task = self.get_abbreviations_from_components_async(components)
            else:
                task = asyncio.create_task(self._return_none())
            tasks.append(task)

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle exceptions and convert to proper format
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                print(f"Error processing components {i}: {result}")
                processed_results.append(None)
            else:
                processed_results.append(result)

        return processed_results

    async def _return_none(self) -> None:
        """Helper method to return None asynchronously"""
        return None
