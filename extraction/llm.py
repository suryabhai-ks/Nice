import os
from langchain_openai import AzureChatOpenAI
from typing import Optional, Dict, Any, List
import json
import asyncio
from config import Config

class AzureOpenAIClient:
    def __init__(self, max_concurrent_requests: int = None):
        """Initialize the Azure OpenAI client with concurrency control"""
        # Validate configuration
        if not Config.validate_config():
            raise ValueError("Invalid configuration. Please check your environment variables.")
        
        # Initialize Azure OpenAI client
        self.llm = AzureChatOpenAI(
            azure_endpoint=Config.get_azure_endpoint(),
            api_key=Config.get_azure_api_key(),
            api_version=Config.AZURE_API_VERSION,
            azure_deployment=Config.get_azure_deployment_name(),
            model=Config.MODEL_NAME
        )
        
        # Initialize structured output with VietnamAddressList
        from extraction.model import VietnamAddressList
        self.structured_llm = self.llm.with_structured_output(VietnamAddressList, method="json_schema")
        
        # Use config default if not provided
        max_requests = max_concurrent_requests or Config.MAX_CONCURRENT_REQUESTS
        self.semaphore = asyncio.Semaphore(max_requests)
        self.addresses_per_request = Config.ADDRESSES_PER_REQUEST
    
    async def extract_address_components_batch_async(self, addresses: List[str]) -> List[Optional[Dict[str, Any]]]:
        """Extract address components from multiple addresses in a single request"""
        # Filter out blank addresses
        valid_addresses = []
        address_indices = []
        
        for i, address in enumerate(addresses):
            if address and str(address).strip() not in ['', '(Blank)', 'nan', 'None']:
                valid_addresses.append(address)
                address_indices.append(i)
        
        if not valid_addresses:
            return [None] * len(addresses)
        
        # Create prompt for batch extraction
        addresses_text = "\n".join([f"{i+1}. {addr}" for i, addr in enumerate(valid_addresses)])
        
        prompt = f"""
        Extract and structure the following Vietnamese addresses into components:
        
        {addresses_text}
        
        For each address, extract the following components if present:
        - unit: Unit or apartment number (e.g., P.101, Căn 205, Phòng 12A)
        - floor: Floor or level number (e.g., 3F, Tầng 12, 18/F, Lầu 5)
        - building: Building or tower name (e.g., Vincom Center, Landmark 81)
        - street_number: Street or house number (e.g., 25A, 123, 45/7)
        - street_name: Street name (e.g., Nguyen Trai, Le Loi, Pham Ngoc Thach)
        - ward_or_district: Ward or District name (e.g., Phường Ben Nghe, Quận 1, Phường Trung Văn)
        - confidence_level: Set to 'High', 'Mid', or 'Low' based on extraction confidence
        - searched_fields: Always set to null
        
        Return exactly {len(valid_addresses)} address objects in the addresses array.
        Extract all available information accurately from each address.
        """
        
        async with self.semaphore:
            try:
                response = await self.structured_llm.ainvoke(prompt)
                
                # Convert response to list of dictionaries
                if hasattr(response, 'addresses') and response.addresses:
                    extracted_addresses = [addr.dict() for addr in response.addresses]
                else:
                    extracted_addresses = []
                
                # Ensure we have the right number of results
                while len(extracted_addresses) < len(valid_addresses):
                    extracted_addresses.append(None)
                
                # Map back to original positions including blank addresses
                results = [None] * len(addresses)
                for i, valid_idx in enumerate(address_indices):
                    if i < len(extracted_addresses):
                        results[valid_idx] = extracted_addresses[i]
                
                return results
                
            except Exception as e:
                print(f"Error in batch extraction: {str(e)}")
                return [None] * len(addresses)
    
    def _convert_to_json_serializable(self, obj):
        """Convert objects to JSON serializable format"""
        if isinstance(obj, dict):
            return {key: self._convert_to_json_serializable(value) for key, value in obj.items()}
        elif hasattr(obj, 'dict'):
            return obj.dict()
        elif hasattr(obj, '__dict__'):
            result = {}
            for key, value in obj.__dict__.items():
                result[key] = self._convert_to_json_serializable(value)
            return result
        elif isinstance(obj, list):
            return [self._convert_to_json_serializable(item) for item in obj]
        else:
            return obj
    
    async def extract_address_components_async(self, address: str, use_grounding: bool = True):
        """Extract address components asynchronously using Azure OpenAI structured output"""
        from extraction.model import VietnamAddress
        
        # Skip processing if address is "(Blank)"
        if address.strip() == "(Blank)":
            print(f"  Skipping blank address: {address}")
            return None
        
        # Create structured LLM for single address extraction
        structured_single_llm = self.llm.with_structured_output(VietnamAddress, method="json_schema")
        
        prompt = f"""
        Extract and structure the following Vietnamese address into components:
        Address: "{address}"
        
        Please extract the following components if present:
        - unit: Unit or apartment number (e.g., P.101, Căn 205, Phòng 12A)
        - floor: Floor or level number (e.g., 3F, Tầng 12, 18/F, Lầu 5)
        - building: Building or tower name (e.g., Vincom Center, Landmark 81)
        - street_number: Street or house number (e.g., 25A, 123, 45/7)
        - street_name: Street name (e.g., Nguyen Trai, Le Loi, Pham Ngoc Thach)
        - ward_or_district: Ward or District name (e.g., Phường Ben Nghe, Quận 1, Phường Trung Văn)
        
        Set 'confidence_level' to 'High', 'Mid', or 'Low' based on your confidence in the extraction accuracy.
        Set 'searched_fields' to null.
        
        Extract all available information accurately.
        """
        
        async with self.semaphore:
            try:
                response = await structured_single_llm.ainvoke(prompt)
                
                if response:
                    result = response.dict() if hasattr(response, 'dict') else self._convert_to_json_serializable(response)
                    return result
                else:
                    return None
                    
            except Exception as e:
                print(f"Error in extraction for '{address}': {str(e)}")
                return None
           
        if not initial_result or not use_grounding:
            return initial_result
        
  
        
       