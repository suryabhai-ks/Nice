import pandas as pd
from typing import List, Dict, Any, Optional
from pathlib import Path
import json
import asyncio

from extraction.llm import AzureOpenAIClient
from extraction.gmaps import GoogleMapsClient
from config import Config

class AddressExtractor:
    def __init__(self, max_concurrent_requests: int = None):
        """Initialize the address extractor with Azure OpenAI client and concurrency control"""
        # Use config default if not provided
        max_requests = max_concurrent_requests or Config.MAX_CONCURRENT_REQUESTS
        self.llm_client = AzureOpenAIClient(max_requests)
        self.gmaps_client = GoogleMapsClient(max_requests)
        self.max_workers = max_requests
        self.addresses_per_request = Config.ADDRESSES_PER_REQUEST
    
    def read_excel_file(self, file_path: str, address_column: str = 'Full_Address') -> pd.DataFrame:
        """Read addresses from Excel file"""
        try:
            df = pd.read_excel(file_path)
            if address_column not in df.columns:
                raise ValueError(f"Column '{address_column}' not found in Excel file. Available columns: {list(df.columns)}")
            return df
        except Exception as e:
            print(f"Error reading Excel file: {e}")
            raise
    
    def extract_addresses_from_dataframe(self, df: pd.DataFrame, address_column: str = 'Full_Address', 
                                       limit: Optional[int] = None,
                                       output_file: str = 'extracted_addresses.xlsx',
                                       use_grounding: bool = True) -> List[Dict[str, Any]]:
        """Wrapper to run async extraction in sync context"""
        return asyncio.run(self.extract_addresses_from_dataframe_async(df, address_column, limit, output_file))
    
    async def extract_addresses_from_dataframe_async(self, df: pd.DataFrame, address_column: str = None, 
                                                   limit: Optional[int] = None,
                                                   output_file: str = None) -> List[Dict[str, Any]]:
        """Extract address components from all addresses in dataframe asynchronously with batch processing"""
        # Use config defaults if not provided
        address_column = address_column or Config.DEFAULT_ADDRESS_COLUMN
        output_file = output_file or Config.DEFAULT_OUTPUT_FILE
        
        addresses = df[address_column].dropna().tolist()
        
        # Apply limit if specified
        if limit and limit > 0:
            addresses = addresses[:limit]
            print(f"Processing limited to {limit} addresses")
        
        results = []
        total_addresses = len(addresses)
        
        # Process in chunks of addresses_per_request
        for chunk_start in range(0, total_addresses, self.addresses_per_request):
            chunk_end = min(chunk_start + self.addresses_per_request, total_addresses)
            address_chunk = addresses[chunk_start:chunk_end]

            print(f"\nProcessing addresses {chunk_start + 1} to {chunk_end}")

            # Stage 1: LLM extraction
            extracted_batch = await self.llm_client.extract_address_components_batch_async(address_chunk)

            # Stage 2: Get location abbreviations from LLM extracted components (Two-stage process)
            location_abbreviations_batch = await self.gmaps_client.get_abbreviations_from_components_batch_async(extracted_batch)

            # Stage 3: Fallback to geocoding API for missing/incomplete extractions
            for i, (address, extracted, location_abbreviations) in enumerate(zip(address_chunk, extracted_batch, location_abbreviations_batch)):
                actual_index = chunk_start + i
                row_index = df[df[address_column] == address].index[0] if address in df[address_column].values else actual_index
                row_index = int(row_index)

                # Determine if LLM extraction is missing or incomplete (missing key fields)
                key_fields = ['building', 'street_number', 'street_name', 'city_name', 'complete_address']
                needs_geocoding = (
                    not extracted or
                    any((not extracted.get(field)) for field in key_fields)
                )


                geocoded_data = None
                if needs_geocoding:
                    # Use geocoding API with the full original address as fallback
                    geocoded_data = await self.gmaps_client._geocode_and_extract_abbreviations(address)

                # Merge LLM and geocoding results, prefer LLM but fill missing with geocoding
                merged = extracted.copy() if extracted else {}
                if location_abbreviations:
                    for k, v in location_abbreviations.items():
                        if not merged.get(k):
                            merged[k] = v
                if geocoded_data:
                    for k, v in geocoded_data.items():
                        # Always set complete_address from geocoding if available
                        if k == 'complete_address' and v:
                            merged[k] = v
                        elif not merged.get(k) or not merged[k]:
                            merged[k] = v

                result = {
                    'original_address': address,
                    'row_index': row_index,
                    'extracted_data': merged if merged else None,
                    'success': bool(merged)
                }

                if merged:
                    location_info = ""
                    city_name = merged.get('city_name') or ''
                    abbr = merged.get('abbreviation') or ''
                    location_info = f" | City: {city_name} | Abbreviation: {abbr}"
                    print(f"✓ ({actual_index + 1}/{total_addresses}) Successfully extracted: {merged}{location_info}")
                else:
                    print(f"✗ ({actual_index + 1}/{total_addresses}) Failed to extract address components")

                results.append(result)

            # Save intermediate results every batch
            if len(results) % 500 == 0:
                batch_num = len(results) // 500
                self._save_intermediate_results(results[-len(address_chunk):], output_file, batch_num)

        return results
    
    def _save_intermediate_results(self, results: List[Dict[str, Any]], output_file: str, batch_num: int):
        """Save intermediate results with batch number"""
        output_path = Path(output_file)
        intermediate_file = output_path.parent / f"{output_path.stem}_batch_{batch_num:03d}{output_path.suffix}"
        
        if output_path.suffix.lower() in ['.xlsx', '.xls']:
            self._save_as_excel(results, str(intermediate_file))
        else:
            self._save_as_json(results, str(intermediate_file))
        
        print(f"Intermediate results saved to {intermediate_file}")
    
    def save_results(self, results: List[Dict[str, Any]], output_file: str):
        """Save extraction results to file"""
        output_path = Path(output_file)
        
        if output_path.suffix.lower() == '.json':
            self._save_as_json(results, output_file)
        elif output_path.suffix.lower() in ['.xlsx', '.xls']:
            self._save_as_excel(results, output_file)
        else:
            raise ValueError("Output file must be .json, .xlsx, or .xls")
    
    def _save_as_json(self, results: List[Dict[str, Any]], output_file: str):
        """Save results as JSON"""
        json_results = []
        for result in results:
            json_result = result.copy()
            if result['extracted_data'] and isinstance(result['extracted_data'], dict):
                json_result['extracted_data'] = result['extracted_data']
            json_results.append(json_result)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(json_results, f, indent=2, ensure_ascii=False)
        print(f"Results saved to {output_file}")
    
    def _save_as_excel(self, results: List[Dict[str, Any]], output_file: str):
        """Save results as Excel"""
        flattened_results = []
        
        for result in results:
            flat_result = {
                'original_address': result['original_address'],
                'row_index': result['row_index'],
                'success': result['success']
            }
            
            # Flatten extracted data
            if result['extracted_data']:
                for key, value in result['extracted_data'].items():
                    # Remove unwanted columns
                    if key in ['searched_fields', 'ward_or_district', 'abbreviation']:
                        continue
                    elif key == 'city_name':
                        flat_result['extracted_city_name'] = value
                    elif key == 'city_abbreviation':
                        flat_result['extracted_city_abbreviation'] = value
                    elif key == 'district_name':
                        flat_result['extracted_district_name'] = value
                    elif key == 'district_abbreviation':
                        flat_result['extracted_district_abbreviation'] = value
                    elif key == 'ward_name':
                        flat_result['extracted_ward_name'] = value
                    elif key == 'ward_abbreviation':
                        flat_result['extracted_ward_abbreviation'] = value
                    elif key == 'complete_address':
                        flat_result['extracted_complete_address'] = value
                    else:
                        flat_result[f'extracted_{key}'] = value
            else:
                # Add empty columns for failed extractions
                for field in [
                    'unit', 'floor', 'building', 'street_number', 'street_name', 'confidence_level',
                    'city_name', 'city_abbreviation', 'district_name', 'district_abbreviation', 'ward_name', 'ward_abbreviation', 'complete_address']:
                    # Remove unwanted columns
                    if field in ['searched_fields', 'ward_or_district', 'abbreviation']:
                        continue
                    elif field == 'city_name':
                        flat_result['extracted_city_name'] = None
                    elif field == 'city_abbreviation':
                        flat_result['extracted_city_abbreviation'] = None
                    elif field == 'district_name':
                        flat_result['extracted_district_name'] = None
                    elif field == 'district_abbreviation':
                        flat_result['extracted_district_abbreviation'] = None
                    elif field == 'ward_name':
                        flat_result['extracted_ward_name'] = None
                    elif field == 'ward_abbreviation':
                        flat_result['extracted_ward_abbreviation'] = None
                    elif field == 'complete_address':
                        flat_result['extracted_complete_address'] = None
                    else:
                        flat_result[f'extracted_{field}'] = None
            
            flattened_results.append(flat_result)
        
        df_results = pd.DataFrame(flattened_results)
        df_results.to_excel(output_file, index=False)
        print(f"Results saved to {output_file}")
    
    def extract_single_address(self, address: str) -> Optional[Dict[str, Any]]:
        """Extract components from a single address synchronously"""
        return asyncio.run(self._extract_single_address_async(address))

    async def _extract_single_address_async(self, address: str) -> Optional[Dict[str, Any]]:
        """Extract components and location abbreviations from a single address asynchronously (Two-stage process)"""
        # Stage 1: LLM extraction
        extracted = await self.llm_client.extract_address_components_async(address)

        # Stage 2: Get location abbreviations from LLM extracted components
        if extracted:
            location_abbreviations = await self.gmaps_client.get_abbreviations_from_components_async(extracted)

            # Add location data to extracted data if both exist
            if location_abbreviations:
                # Convert dictionary to separate comma-separated strings
                city_names = list(location_abbreviations.keys())
                abbreviations = list(location_abbreviations.values())

                extracted['city_name'] = ', '.join(city_names) if city_names else None
                extracted['abbreviation'] = ', '.join(abbreviations) if abbreviations else None

        return extracted
    
    def get_extraction_summary(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate summary statistics for extraction results"""
        total = len(results)
        successful = sum(1 for r in results if r['success'])
        failed = total - successful
        
        confidence_counts = {'High': 0, 'Mid': 0, 'Low': 0, 'Unknown': 0}
   

        
        for result in results:
            if result['success'] and result['extracted_data']:
                confidence = result['extracted_data'].get('confidence_level', 'Unknown')
                confidence_counts[confidence] = confidence_counts.get(confidence, 0) + 1
                
                # Only use the new searched_fields format
                searched_fields_list = result['extracted_data'].get('searched_fields', [])
             
        return {
            'total_addresses': total,
            'successful_extractions': successful,
            'failed_extractions': failed,
            'success_rate': f"{(successful/total*100):.1f}%" if total > 0 else "0%",
            'confidence_distribution': confidence_counts,
       
  
        }
        print(f"Results saved to {output_file}")
    
    def get_extraction_summary(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate summary statistics for extraction results"""
        total = len(results)
        successful = sum(1 for r in results if r['success'])
        failed = total - successful
        
        confidence_counts = {'High': 0, 'Mid': 0, 'Low': 0, 'Unknown': 0}
        searched_fields = {}
 
        
        for result in results:
            if result['success'] and result['extracted_data']:
                confidence = result['extracted_data'].get('confidence_level', 'Unknown')
                confidence_counts[confidence] = confidence_counts.get(confidence, 0) + 1
                
                # Only use the new searched_fields format
                searched_fields_list = result['extracted_data'].get('searched_fields', [])
                
                if searched_fields_list:
                    for field in searched_fields_list:
                        searched_fields[field] = searched_fields.get(field, 0) + 1
                    
        
        return {
            'total_addresses': total,
            'successful_extractions': successful,
            'failed_extractions': failed,
            'success_rate': f"{(successful/total*100):.1f}%" if total > 0 else "0%",
            'confidence_distribution': confidence_counts,
            'searched_fields': searched_fields,
      
        }
