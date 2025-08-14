import argparse
import os
from pathlib import Path
import json

from extraction.extract import AddressExtractor
from config import Config

def main():
    # Validate configuration before starting
    if not Config.validate_config():
        print("Configuration validation failed. Please check your .env file.")
        return
    
    parser = argparse.ArgumentParser(description='Extract Vietnamese Address Components using Google GenAI')
    parser.add_argument('--excel-file', '-f', type=str, 
                       default=Config.DEFAULT_EXCEL_FILE,
                       help=f'Excel file containing addresses (default: {Config.DEFAULT_EXCEL_FILE})')
    parser.add_argument('--address-column', '-c', type=str,
                       default=Config.DEFAULT_ADDRESS_COLUMN,
                       help=f'Column name containing addresses (default: {Config.DEFAULT_ADDRESS_COLUMN})')
    parser.add_argument('--limit', '-l', type=int, default=None,
                       help='Limit the number of addresses to process')
    parser.add_argument('--output', '-o', type=str,
                       default=Config.DEFAULT_OUTPUT_FILE,
                       help=f'Output file (.json or .xlsx) (default: {Config.DEFAULT_OUTPUT_FILE})')
    parser.add_argument('--single-address', '-s', type=str,
                       help='Process a single address instead of Excel file')
    parser.add_argument('--max-concurrent', '-m', type=int, default=Config.MAX_CONCURRENT_REQUESTS,
                       help=f'Maximum concurrent API requests (default: {Config.MAX_CONCURRENT_REQUESTS})')
    parser.add_argument('--skip', type=int, default=0,
                       help='Number of addresses to skip before processing (default: 0)')
    parser.add_argument('--show-config', action='store_true',
                       help='Show current configuration and exit')
    
    args = parser.parse_args()
    
    # Show configuration if requested
    if args.show_config:
        print("Current Configuration:")
        print("=" * 50)
        config_summary = Config.get_config_summary()
        for key, value in config_summary.items():
            print(f"{key}: {value}")
        return
    
    # Initialize extractor with concurrency control
    extractor = AddressExtractor(max_concurrent_requests=args.max_concurrent)

    
    if args.single_address:
        # Process single address (synchronous for single address)
        print(f"Processing single address: {args.single_address}")
        result = extractor.extract_single_address(args.single_address)
        
        if result:
            print("\nExtraction Result:")
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print("Failed to extract address components")
        return
    
    # Process Excel file
    excel_path = Path(args.excel_file)
    if not excel_path.exists():
        print(f"Error: Excel file '{args.excel_file}' not found")
        return
    
    try:
        # Read Excel file
        print(f"Reading addresses from: {args.excel_file}")
        df = extractor.read_excel_file(args.excel_file, args.address_column)
        print(f"Found {len(df)} rows in Excel file")
        
        # Extract addresses with async processing and periodic saving
        print(f"Starting async extraction")
        print(f"Max concurrent requests: {args.max_concurrent}")
        if args.limit:
            print(f"Processing limit: {args.limit}")
        
        # Apply skip before limit
        if args.skip > 0:
            df = df.iloc[args.skip:].reset_index(drop=True)
            print(f"Skipped first {args.skip} addresses")
        results = extractor.extract_addresses_from_dataframe(
            df, args.address_column, args.limit, args.output
        )
        
        # Save final results
        extractor.save_results(results, args.output)
        
        # Print summary
        summary = extractor.get_extraction_summary(results)
        print("\n" + "="*60)
        print("EXTRACTION SUMMARY")
        print("="*60)
        print(f"Total addresses: {summary['total_addresses']}")
        print(f"Successful extractions: {summary['successful_extractions']}")
        print(f"Failed extractions: {summary['failed_extractions']}")
        print(f"Success rate: {summary['success_rate']}")
        
        if summary['confidence_distribution']:
            print(f"\nConfidence distribution:")
            for conf, count in summary['confidence_distribution'].items():
                if count > 0:
                    print(f"  {conf}: {count}")
    
    except Exception as e:
        print(f"Error processing file: {e}")



if __name__ == "__main__":
    main()
